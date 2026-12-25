import { expect, test, type Page } from '@playwright/test'
import { expectAccessible, expectNoSideScroll, login, NO_PERMISSION, settled } from './helpers'

/** รูปวาดในเบราว์เซอร์ ไม่มีรูปคนจริงในชุดทดสอบ */
async function picture(page: Page) {
  const data = await page.evaluate(() => {
    const canvas = document.createElement('canvas')
    canvas.width = 300
    canvas.height = 200
    const paint = canvas.getContext('2d')!
    paint.fillStyle = '#2b6e5b'
    paint.fillRect(0, 0, 150, 200)
    paint.fillStyle = '#f2b65a'
    paint.fillRect(150, 0, 150, 200)
    return canvas.toDataURL('image/png').split(',')[1]
  })
  return { name: 'me.png', mimeType: 'image/png', buffer: Buffer.from(data, 'base64') }
}

for (const [who, email] of [['student', 'pon@example.com'], ['teacher', 'demo@example.com'], ['admin', 'admin@example.com']]) {
  test(`${who} adds, adjusts and removes a profile picture`, async ({ page }) => {
    await login(page, email)
    await page.goto('/profile')
    const top = page.getByRole('button', { name: /^บัญชีของ/ }).locator('.avatar img')
    await expect(top).toHaveCount(0)
    await page.getByRole('button', { name: 'เพิ่มรูปโปรไฟล์' }).click()
    const dialog = page.getByRole('dialog', { name: 'รูปโปรไฟล์' })
    await dialog.getByLabel('เลือกรูปโปรไฟล์').setInputFiles({ name: 'x.svg', mimeType: 'image/svg+xml', buffer: Buffer.from('<svg/>') })
    await expect(dialog.getByRole('alert')).toContainText('JPEG, PNG หรือ WebP')
    await dialog.getByLabel('เลือกรูปโปรไฟล์').setInputFiles(await picture(page))
    const crop = dialog.getByRole('img', { name: /ตัวอย่างรูป/ })
    const before = await crop.evaluate((canvas: HTMLCanvasElement) => canvas.toDataURL())
    await crop.press('ArrowRight')
    await expect.poll(() => crop.evaluate((canvas: HTMLCanvasElement) => canvas.toDataURL())).not.toBe(before)
    await dialog.getByLabel('ขนาด').fill('2')
    await expectAccessible(page, 'cropper')
    await dialog.getByRole('button', { name: 'บันทึกรูป' }).click()
    await expect(dialog).toHaveCount(0)
    await expect(top).toHaveJSProperty('naturalWidth', 512)

    const first = await top.getAttribute('src')
    await page.getByRole('button', { name: 'ปรับรูปเดิม' }).click()
    await dialog.getByRole('button', { name: /หมุน/ }).click()
    await dialog.getByRole('button', { name: 'บันทึกรูป' }).click()
    await expect(top).not.toHaveAttribute('src', first!)
    await page.reload()
    await expect(top).toHaveJSProperty('naturalWidth', 512)

    await page.getByRole('button', { name: 'ลบรูป' }).click()
    await page.getByRole('dialog').getByRole('button', { name: 'ลบรูป' }).click()
    await expect(top).toHaveCount(0)
  })
}

test('teacher opens one student from the list and sees everything about their work', async ({ page }) => {
  await login(page, 'sim@example.com')
  await page.goto('/assignments/7')
  await page.getByRole('link', { name: 'ใบเฟิร์น ตัวอย่าง', exact: true }).click()
  await expect(page.getByRole('heading', { level: 1 })).toHaveText('ใบเฟิร์น ตัวอย่าง')
  await expect(page.getByText('991001')).toBeVisible()
  await expect(page.locator('.tile').filter({ hasText: 'ส่งแล้ว' })).toContainText('1/1')
  await expect(page.locator('tbody tr').first()).toContainText('สถิติของคะแนนสอบ')
  await expect(page.locator('.panel').filter({ hasText: 'ความคล้ายของโค้ด' }).getByRole('link').first()).toBeVisible()
  await expect(page.getByText('ดาวเหนือ')).toHaveCount(0)
  for (const width of [1440, 820, 390]) {
    await page.setViewportSize({ width, height: 900 })
    await settled(page)
    await expectNoSideScroll(page)
    await expectAccessible(page, `student ${width}`)
  }
  const here = page.url()
  await page.getByRole('link', { name: /^ดูโค้ด/ }).first().click()
  await expect(page).toHaveURL(/\/submissions\/\d+$/)

  // ผู้สอนที่ไม่ได้สอนคนนี้ และนักศึกษา เปิดไม่ได้
  for (const [email, seen] of [['kru@example.com', 'ไม่พบ'], ['pim@example.com', NO_PERMISSION]]) {
    await page.context().clearCookies()
    await login(page, email)
    await page.goto(here)
    await expect(page.locator('main')).toContainText(seen)
    await expect(page.getByText('ใบเฟิร์น')).toHaveCount(0)
  }
})

test('dashboards count people, passes and pairs', async ({ page }) => {
  await login(page, 'sim@example.com')
  for (const label of ['นักศึกษา', 'ผู้ส่งงานแล้ว', 'คะแนนเฉลี่ย', 'ผ่านทุกชุด', 'ยังไม่ผ่าน', 'โค้ดคล้ายที่ควรดู']) {
    await expect(page.locator('.tile').filter({ hasText: label })).toBeVisible()
  }
})
