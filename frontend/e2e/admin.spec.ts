import { readFile } from 'node:fs/promises'
import { expect, test } from '@playwright/test'
import { login, menu, setFirstPassword } from './helpers'

test('admin creates an account that must set its own password', async ({ page, browser }) => {
  await login(page, 'admin@example.com')
  await expect(menu(page)).toHaveText(['ภาพรวม', 'งาน', 'การส่ง', 'รายวิชา', 'รายงาน', 'ผู้ใช้', 'บันทึกการใช้งาน', 'ตั้งค่าระบบ'])
  await menu(page).filter({ hasText: 'ผู้ใช้' }).click()
  await page.getByRole('button', { name: 'เพิ่มผู้ใช้' }).click()
  const dialog = page.getByRole('dialog')
  await dialog.getByLabel('ชื่อ-นามสกุล').fill('มานี มีนา')
  await dialog.getByLabel('อีเมล').fill('manee@example.com')
  await dialog.getByLabel('รหัสนักศึกษา').fill('660001')
  await dialog.getByRole('button', { name: 'สร้างบัญชี' }).click()
  await expect(dialog.getByRole('heading')).toHaveText('รหัสผ่านชั่วคราว')
  const temporary = await dialog.locator('code').innerText()
  await dialog.getByRole('button', { name: 'ปิด', exact: true }).click()

  await page.getByLabel('ค้นหาชื่อ อีเมล หรือรหัสนักศึกษา').fill('660001')
  const row = page.getByRole('row').filter({ hasText: 'manee@example.com' })
  await expect(page.getByRole('row')).toHaveCount(2)
  await expect(row).toContainText('ยังไม่ได้ตั้งรหัสผ่านเอง')

  const other = await (await browser.newContext()).newPage()
  await other.goto('/login')
  await other.getByLabel('อีเมล').fill('manee@example.com')
  await other.getByLabel('รหัสผ่าน').fill(temporary)
  await other.getByRole('button', { name: 'เข้าสู่ระบบ' }).click()
  await setFirstPassword(other, temporary)

  await row.getByRole('button', { name: /คำสั่งอื่น/ }).click()
  await row.getByRole('button', { name: 'ปิดใช้งาน' }).click()
  await page.getByRole('dialog').getByRole('button', { name: 'ปิดใช้งาน' }).click()
  await expect(row).toContainText('ปิดใช้งาน')
  await other.reload()
  await expect(other.getByRole('button', { name: 'เข้าสู่ระบบ' })).toBeVisible()
  await other.context().close()

  await menu(page).filter({ hasText: 'บันทึกการใช้งาน' }).click()
  await expect(page.getByRole('cell', { name: /สร้างบัญชี/ }).first()).toBeVisible()
  await expect(page.locator('table')).not.toContainText(/[a-z]+_[a-z]+/) // ไม่มีชื่อเหตุการณ์ดิบ
})

test('admin deletes only an account that was never used', async ({ page }) => {
  await login(page, 'admin@example.com')
  await page.goto('/users')
  await page.getByRole('button', { name: 'เพิ่มผู้ใช้' }).click()
  const dialog = page.getByRole('dialog')
  await dialog.getByLabel('ชื่อ-นามสกุล').fill('สร้าง ผิด')
  await dialog.getByLabel('อีเมล').fill('mistake@example.com')
  await dialog.getByRole('button', { name: 'สร้างบัญชี' }).click()
  await dialog.getByRole('button', { name: 'ปิด', exact: true }).click()

  const remove = async (email: string) => {
    await page.getByLabel('ค้นหาชื่อ อีเมล หรือรหัสนักศึกษา').fill(email)
    const row = page.getByRole('row').filter({ hasText: email })
    await expect(page.getByRole('row')).toHaveCount(2)
    await row.getByRole('button', { name: /คำสั่งอื่น/ }).click()
    await row.getByRole('button', { name: 'ลบถาวร' }).click()
    await dialog.getByRole('button', { name: 'ลบถาวร' }).click()
  }
  await remove('demo@example.com')
  await expect(dialog.getByRole('alert')).toContainText('ให้ปิดใช้งานแทน')
  await dialog.getByRole('button', { name: 'ยกเลิก' }).click()
  await remove('mistake@example.com')
  await expect(page.getByText('ไม่พบผู้ใช้ที่ตรงกับตัวกรองนี้')).toBeVisible()
  await page.goto('/audit-logs')
  await expect(page.getByRole('cell', { name: /ลบบัญชีถาวร/ }).first()).toContainText('บัญชีที่ลบแล้ว สร้าง ผิด')
})

test('admin imports students from CSV into a section', async ({ page }) => {
  await login(page, 'admin@example.com')
  await page.goto('/users/import')
  const csv = (text: string) => ({ name: 'students.csv', mimeType: 'text/csv', buffer: Buffer.from('\ufeff' + text) })
  const file = page.getByLabel('ไฟล์ CSV')
  await file.setInputFiles(csv('email,full_name,student_code\nbad,สมชาย,1\nadmin@example.com,ซ้ำ,2\n'))
  await expect(page.getByText('อีเมลไม่ถูกต้อง')).toBeVisible()
  await expect(page.getByText('อีเมลนี้มีบัญชีอยู่แล้ว')).toBeVisible()
  await expect(page.getByRole('button', { name: /สร้างบัญชี/ })).toBeDisabled()

  await file.setInputFiles(csv('email,full_name,student_code\ncsv1@example.com,สมชาย ใจดี,670001\ncsv2@example.com,สมหญิง,670002\n'))
  await page.getByLabel('เพิ่มเข้ากลุ่มเรียน').selectOption({ label: 'SEED1 กลุ่ม นำเข้า ภาคเรียน 1/2569' })
  const downloading = page.waitForEvent('download')
  await page.getByRole('button', { name: 'สร้างบัญชี 2 คน' }).click()
  const saved = await readFile(await (await downloading).path(), 'utf-8')
  expect(saved).toContain('สมชาย ใจดี')
  expect(saved.trim().split('\n')).toHaveLength(3)
  await page.getByRole('link', { name: 'เสร็จสิ้น' }).click()
  await expect(page.getByRole('heading', { name: 'นักศึกษา 2 คน' })).toBeVisible()
})

test('sidebar shows the focus ring only for the keyboard', async ({ page }) => {
  await login(page, 'admin@example.com')
  const link = menu(page).filter({ hasText: 'บันทึกการใช้งาน' })
  const outline = () => link.evaluate((element) => getComputedStyle(element).outlineStyle)
  await link.click()
  await expect(page.getByRole('heading', { name: 'บันทึกการใช้งาน' })).toBeVisible() // focus ย้ายไปที่เนื้อหาแล้ว
  await page.keyboard.press('Shift')
  expect(await outline()).toBe('none')
  await link.focus()
  await page.keyboard.press('Shift+Tab')
  await page.keyboard.press('Tab')
  expect(await outline()).toBe('solid')
})
