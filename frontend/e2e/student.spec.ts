import { expect, test } from '@playwright/test'
import { expectNoSideScroll, menu, setFirstPassword } from './helpers'

test('new student sets a password, then joins with a code on a phone', async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 812 })
  await page.goto('/login')
  await page.getByLabel('อีเมล').fill('first@example.com')
  await page.getByLabel('รหัสผ่าน').fill('e2e-temporary')
  await page.getByRole('button', { name: 'เข้าสู่ระบบ' }).click()
  await expect(page.getByRole('heading', { name: 'ตั้งรหัสผ่านใหม่' })).toBeVisible()
  await page.goto('/courses')
  await setFirstPassword(page, 'e2e-temporary', 'รายวิชาของฉัน')

  await page.getByRole('button', { name: 'เปิดเมนู' }).click()
  await expect(menu(page)).toHaveText(['ภาพรวม', 'รายวิชา', 'บัญชีของฉัน'])
  await menu(page).filter({ hasText: 'รายวิชา' }).click()
  await expect(page.getByText('คุณยังไม่ได้เข้าร่วมวิชาใด')).toBeVisible()
  const dialog = page.getByRole('dialog')
  await page.getByRole('button', { name: 'เข้าร่วมวิชา' }).click()
  await dialog.getByLabel('รหัสเข้าร่วม').fill('WRONG')
  await dialog.getByRole('button', { name: 'เข้าร่วม' }).click()
  await expect(dialog.getByRole('alert')).toContainText('ไม่พบรหัส')
  await dialog.getByLabel('รหัสเข้าร่วม').fill('e2ejoincde')
  await dialog.getByRole('button', { name: 'เข้าร่วม' }).click()
  await expect(dialog).toHaveCount(0)
  await expect(page.getByRole('listitem')).toContainText('SEED1')
  await expect(page.locator('#content')).not.toContainText('E2EJOINCDE')
  await expectNoSideScroll(page)

  await page.goto('/sections/2')
  await expect(page.getByRole('heading', { name: 'ภาพรวม' })).toBeVisible()
})
