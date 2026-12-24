import { expect, test } from '@playwright/test'
import { expectAccessible, login, settled, still } from './helpers'

const hidden = () => [...document.querySelectorAll('#content *, .login *')].filter((item) => {
  const { opacity } = getComputedStyle(item)
  return Number(opacity) < 1 && !item.matches('input[type=file], .scene-scan')
}).map((item) => `${item.tagName}.${item.className}`)

test('with reduced motion nothing moves and nothing is hidden', async ({ page }) => {
  await page.emulateMedia({ reducedMotion: 'reduce' })
  await page.goto('/login')
  expect(await page.evaluate(hidden)).toEqual([])
  await login(page, 'nam@example.com')
  for (const path of ['/', '/assignments/3', '/submissions/7']) {
    await page.goto(path)
    await expect(page.getByRole('heading', { level: 1 })).toBeVisible()
    await expect(page.getByText('กำลังโหลดข้อมูล')).toHaveCount(0)
    await expect(page.locator('html')).not.toHaveClass(/aos-ready/)
    await expect.poll(() => page.evaluate(hidden)).toEqual([]) // ไม่ได้เลื่อนหน้าเลย
  }
})

test('content stays visible when the scroll and motion code fails', async ({ page }) => {
  await page.route(/\/aos(\.js|\/dist\/aos\.js)|motionFeatures/, (route) =>
    route.request().url().includes('motionFeatures') ? route.abort() : route.fulfill({ contentType: 'text/javascript', body: 'export default { init() { throw new Error("broken") }, refresh() {} }' }))
  await login(page, 'demo@example.com')
  await page.goto('/assignments/3?tab=problem')
  await expect(page.getByRole('heading', { name: 'ทดลองรันด้วยเฉลย' })).toBeVisible()
  await page.waitForTimeout(600)
  await expect(page.locator('html')).not.toHaveClass(/aos-ready/)
  expect(await page.evaluate(hidden)).toEqual([])
  await page.getByRole('button', { name: 'เขียนหรือวางโค้ด' }).click()
  await expect(page.getByRole('textbox', { name: /โค้ดภาษา/ })).toBeVisible()
})

test('sections below the fold appear on scroll and after a route change', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 600 })
  await login(page, 'demo@example.com')
  await page.goto('/assignments/3?tab=problem')
  const last = page.locator('section', { hasText: 'ทดลองรันด้วยเฉลย' }).last()
  await expect(last).toHaveCSS('opacity', '0')
  await page.mouse.wheel(0, 3000)
  await expect(last).toHaveCSS('opacity', '1')
  await page.getByRole('navigation', { name: 'เมนูหลัก' }).getByRole('link', { name: 'รายวิชา' }).click()
  await expect(page.locator('#content [data-aos]').first()).toHaveCSS('opacity', '1')
})

test('questions show names as text, keep errors open and give focus back', async ({ page }) => {
  await login(page, 'admin@example.com')
  await page.goto('/users')
  const evil = '<img src=x onerror="window.hit=1">'
  await page.route('**/api/users?*', async (route) => {
    const response = await route.fetch()
    const body = await response.json()
    for (const user of body.items) if (user.email === 'mek@example.com') user.full_name = evil
    await route.fulfill({ response, json: body })
  })
  await page.route('**/api/users/*/status', (route) => route.fulfill({ status: 409, contentType: 'application/json', body: JSON.stringify({ detail: evil }) }))
  await page.reload()
  await settled(page)
  const more = page.getByRole('row', { name: /mek@example\.com/ }).getByRole('button', { name: /คำสั่งอื่น/ })
  await more.focus()
  await page.keyboard.press('Enter')
  await page.getByRole('button', { name: 'ปิดใช้งาน', exact: true }).click()
  const dialog = page.getByRole('dialog', { name: 'ปิดใช้งานบัญชีนี้?' })
  await expect(dialog).toContainText(evil)
  await expect(dialog.getByRole('button', { name: 'ยกเลิก' })).toBeFocused()
  await still(page)
  await expectAccessible(page, 'question')
  await dialog.getByRole('button', { name: 'ปิดใช้งาน' }).click()
  await expect(dialog.getByRole('alert')).toHaveText(evil)
  await still(page)
  await expectAccessible(page, 'question with an error')
  await expect(dialog.locator('img:visible')).toHaveCount(0)
  expect(await page.evaluate(() => 'hit' in window)).toBe(false)
  await page.keyboard.press('Escape')
  await expect(dialog).toHaveCount(0)
  await expect(more).toBeFocused()
})

test('a question closes when the page changes', async ({ page }) => {
  await login(page, 'demo@example.com')
  await page.goto('/assignments')
  await page.getByRole('link', { name: 'แบบฝึกหัด 3 ผลบวก' }).click()
  await page.getByRole('button', { name: 'ปิดงาน' }).click()
  await expect(page.getByRole('dialog')).toBeVisible()
  await page.goBack()
  await expect(page.getByRole('dialog')).toHaveCount(0)
  await expect(page.getByRole('heading', { level: 1, name: 'งาน' })).toBeVisible()
})
