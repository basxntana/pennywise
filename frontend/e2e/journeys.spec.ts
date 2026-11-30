import { expect, test, type Page } from '@playwright/test'

// UI defaults to Bahasa Indonesia, so selectors use the Indonesian labels.
const uniqueEmail = () => `e2e-${Date.now()}-${Math.floor(Math.random() * 1e6)}@example.com`

async function register(page: Page) {
  await page.goto('/')
  await page.getByRole('button', { name: 'Belum punya akun? Daftar' }).click()
  await page.getByLabel('Email').fill(uniqueEmail())
  await page.getByLabel('Kata sandi').fill('e2e-pass-123')
  await page.getByRole('button', { name: 'Daftar', exact: true }).click()
  await expect(page.getByRole('heading', { name: 'Status Keuangan' })).toBeVisible()
}

async function addAccount(page: Page, name = 'Dompet') {
  await page.goto('/settings')
  await page.locator('section', { hasText: 'Akun' }).getByRole('button', { name: '+ Tambah' }).first().click()
  const dialog = page.getByRole('dialog')
  await dialog.getByLabel('Nama akun').fill(name)
  await dialog.getByRole('button', { name: 'Simpan' }).click()
  await expect(dialog).toBeHidden()
}

test('register, add account and expense, see it on the dashboard, log out', async ({ page }) => {
  await register(page)
  await addAccount(page)

  await page.goto('/transactions')
  await page.getByRole('button', { name: '+ Tambah Transaksi' }).click()
  const dialog = page.getByRole('dialog')
  await dialog.getByLabel('Jumlah (IDR)').fill('125000')
  await dialog.getByLabel('Deskripsi').fill('Makan siang tim')
  await dialog.getByRole('button', { name: 'Simpan' }).click()
  await expect(page.getByRole('cell', { name: 'Makan siang tim' })).toBeVisible()

  await page.goto('/')
  await expect(page.locator('.metric', { hasText: 'Pengeluaran' }).first()).toContainText('125.000')

  // The session survives a reload via the HttpOnly refresh cookie...
  await page.reload()
  await expect(page.getByRole('heading', { name: 'Status Keuangan' })).toBeVisible()
  // ...and logout revokes it.
  await page.getByRole('button', { name: 'Keluar' }).click()
  await expect(page.getByRole('button', { name: 'Masuk' })).toBeVisible()
  await page.reload()
  await expect(page.getByRole('button', { name: 'Masuk' })).toBeVisible()
})

test('delete account after confirming the password', async ({ page }) => {
  await register(page)
  await page.goto('/settings')
  await page.getByRole('button', { name: 'Hapus akun' }).click()
  const dialog = page.getByRole('dialog')
  await dialog.getByLabel('Masukkan kata sandi untuk konfirmasi').fill('wrong-pass-1')
  await dialog.getByRole('button', { name: 'Hapus akun' }).click()
  await expect(dialog.getByRole('alert')).toHaveText('Kata sandi salah.')
  await dialog.getByLabel('Masukkan kata sandi untuk konfirmasi').fill('e2e-pass-123')
  await dialog.getByRole('button', { name: 'Hapus akun' }).click()
  await expect(page.getByRole('button', { name: 'Masuk' })).toBeVisible()
  await page.reload()
  await expect(page.getByRole('button', { name: 'Masuk' })).toBeVisible()
})

test('import a CSV: upload, map, preview with an invalid row, commit', async ({ page }) => {
  await register(page)
  await addAccount(page)
  await page.goto('/import')

  const csv = 'Tanggal,Keterangan,Jumlah\n01/11/2026,Gaji,"8.000.000"\n03/11/2026,Kopi,"-25.000"\nxx,Rusak,10\n'
  await page.getByLabel('File').setInputFiles({ name: 'mutasi.csv', mimeType: 'text/csv', buffer: Buffer.from(csv) })
  await page.getByRole('button', { name: 'Unggah' }).click()

  // Columns are pre-selected from their headers; Indonesian decimal comma is the default.
  await expect(page.locator('select[name=date_column]')).toHaveValue('Tanggal')
  await expect(page.locator('select[name=amount_column]')).toHaveValue('Jumlah')
  await page.getByLabel('Format tanggal').selectOption('DMY')
  await page.getByRole('button', { name: 'Lihat pratinjau' }).click()

  await expect(page.locator('.metric', { hasText: 'Siap' })).toContainText('2')
  await expect(page.locator('.metric', { hasText: 'Tidak valid' })).toContainText('1')
  await page.getByRole('button', { name: 'Impor 2 transaksi' }).click()
  await page.getByRole('dialog').getByRole('button', { name: 'Impor 2 transaksi' }).click()
  await expect(page.getByText('2 transaksi berhasil diimpor.')).toBeVisible()

  await page.goto('/transactions')
  await page.getByLabel('Dari').fill('2026-11-01')
  await page.getByLabel('Sampai').fill('2026-11-30')
  await expect(page.getByRole('cell', { name: 'Kopi' })).toBeVisible()
})

test('mobile: secondary pages are reachable through More @mobile', async ({ page }) => {
  await register(page)
  const nav = page.locator('nav.bottom-nav')
  await expect(nav.getByRole('link')).toHaveCount(4)
  await nav.getByRole('button', { name: 'Lainnya' }).click()
  await page.getByRole('dialog').getByRole('link', { name: /Import/ }).click()
  await expect(page.getByRole('heading', { name: 'Import CSV/XLSX' })).toBeVisible()
  await expect(nav.getByRole('button', { name: 'Lainnya' })).toHaveClass(/active/)
})
