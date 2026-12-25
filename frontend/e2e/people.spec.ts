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

/** จำนวนบนการ์ด แถวที่ควรดู หรือคำอธิบายแผนภูมิ แล้วเปิดด้วยแป้นพิมพ์ */
async function openTile(page: Page, label: string) {
  const tile = page.locator('.tile, .due > li, .calm > li, .share dl > div').filter({ has: page.getByRole('link', { name: label, exact: true }) })
  await settled(page)
  const count = parseInt(await tile.locator('dd, b').first().innerText())
  await tile.getByRole('link').focus()
  await page.keyboard.press('Enter')
  return count
}

test('the similar code card opens exactly the pairs it counts', async ({ page }) => {
  for (const who of ['admin', 'sim']) {
    await page.context().clearCookies()
    await login(page, `${who}@example.com`)
    const count = await openTile(page, 'คู่ที่โค้ดคล้ายกัน')
    expect(count).toBeGreaterThan(0)
    await expect(page.getByRole('heading', { level: 1 })).toHaveText('คู่ที่โค้ดคล้ายกัน')
    await expect(page.locator('.list-total')).toHaveText(`ทั้งหมด ${count} คู่`)
    await expect(page.locator('tbody tr')).toHaveCount(Math.min(count, 20))
  }
  // อาจารย์ไม่เห็นชื่อนักศึกษานอกกลุ่ม ตัวกรองอยู่ใน URL และเปิดเทียบโค้ดได้
  await expect(page.getByText('ดาวเหนือ')).toHaveCount(0)
  await page.getByLabel('ระดับ', { exact: true }).selectOption('check')
  await expect(page).toHaveURL(/level=check/)
  await expect(page.locator('tbody tr').first()).toContainText('ควรตรวจสอบ')
  await page.getByLabel('งาน', { exact: true }).selectOption({ index: 1 })
  await expect(page).toHaveURL(/assignment=\d+/)
  await page.getByRole('link', { name: /^เทียบโค้ด/ }).first().click()
  await expect(page.getByRole('heading', { level: 1 })).toContainText('เทียบโค้ด')

  // อาจารย์ที่ไม่มีผลวิเคราะห์ และนักศึกษาซึ่งเปิดไม่ได้
  await page.context().clearCookies()
  await login(page, 'pim@example.com')
  for (const path of ['/similarity', '/students']) {
    await page.goto(path)
    await expect(page.locator('main')).toContainText(NO_PERMISSION)
  }
})

test('every other card opens a list of the same size', async ({ page }) => {
  await login(page, 'sim@example.com')
  for (const label of ['นักศึกษาในกลุ่มที่สอน', 'นักศึกษาที่ส่งงานแล้ว', 'ผ่านทุกชุดทดสอบ', 'ยังไม่ผ่านทุกชุด']) {
    await page.goto('/')
    const count = await openTile(page, label)
    await expect(page.locator('main')).toContainText(count ? `ทั้งหมด ${count} ` : 'ไม่มีการส่งในสถานะนี้')
  }
  // การ์ดที่ไม่มีรายการให้เปิดต้องไม่ดูเหมือนกดได้
  await page.goto('/students')
  await page.locator('tbody').getByRole('link').first().click()
  const plain = page.locator('.tile').first()
  await plain.hover()
  await expect(plain.locator('.go')).toHaveCount(0)
  await expect(plain).toHaveCSS('transform', 'none')
  expect(await plain.evaluate((tile) => getComputedStyle(tile, '::before').content)).toBe('none')
})
