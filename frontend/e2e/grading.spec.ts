import { expect, test } from '@playwright/test'
import { login, settled } from './helpers'

const SOLUTION = 'def twice(n):\n    return n * 2\n\nfor i in range(3):\n    print(twice(i))\n'

test('teacher sets a rubric, sees examples and keeps the old scores until a recheck', async ({ page }) => {
  await login(page, 'demo@example.com')
  await page.goto('/assignments/1/edit?step=grading')
  await expect(page.getByLabel(/^จากชุดทดสอบอย่างเดียว/)).toBeChecked()
  await page.getByLabel(/^แยกเกณฑ์/).check()
  const examples = page.getByRole('listitem').filter({ hasText: 'ผ่านทุกชุด ส่งตรงเวลา' })
  await expect(examples).toContainText('100')
  const save = page.getByRole('button', { name: 'บันทึกเกณฑ์' })

  await page.getByLabel('ผลการทำงานของโปรแกรม (%)').fill('50')
  await expect(page.getByText('รวม 80 จาก 100')).toBeVisible()
  await save.click()
  await expect(page.getByRole('alert')).toContainText('น้ำหนักรวมต้องเป็น 100')
  await page.getByLabel('คุณภาพของโค้ด (%)').fill('20')
  await page.getByRole('button', { name: 'เพิ่มข้อกำหนด' }).click()
  const element = page.getByRole('group', { name: 'ข้อกำหนดที่ 1' })
  await save.click()
  await expect(page.getByRole('alert')).toContainText('กรอกชื่อ')
  await element.getByLabel('ชื่อ').fill('twice')
  await element.getByLabel('หักเมื่อขาด (%)').fill('15')
  const fresh = page.waitForResponse((response) => response.url().endsWith('/rubric') && response.request().method() === 'GET') // หน้าโหลดค่าที่บันทึกแล้วอีกครั้ง
  await save.click()
  await expect(page.getByText('บันทึกเกณฑ์คะแนนแล้ว')).toBeVisible()
  await fresh

  await page.getByRole('button', { name: 'เพิ่มเฉลย' }).click()
  await page.getByLabel('ไฟล์โค้ด').setInputFiles({ name: 'solution.py', mimeType: 'text/plain', buffer: Buffer.from(SOLUTION) })
  await page.getByRole('button', { name: 'เพิ่มเฉลยนี้' }).click()
  await expect(page.getByText('Python วิธีที่ 1', { exact: true })).toBeVisible()
  await page.getByRole('button', { name: /^ดูโค้ด/ }).click()
  await expect(page.getByRole('dialog')).toContainText('def twice')
  await page.getByRole('dialog').getByRole('button', { name: 'ปิด' }).click()

  await page.reload()
  await expect(page.getByLabel('ผลการทำงานของโปรแกรม (%)')).toHaveValue('50')
  await expect(element.getByLabel('ชื่อ')).toHaveValue('twice')
  await page.getByRole('link', { name: 'ถัดไป: ตรวจทาน' }).click()
  await expect(page.getByRole('heading', { name: 'เกณฑ์คะแนน' })).toBeVisible()
})

test('teacher previews a rubric on real submissions without changing a score', async ({ page }) => {
  await login(page, 'kru@example.com')
  await page.goto('/submissions/16')
  // ตัวเลขไล่ขึ้นตอนเปิดหน้า รอให้หยุดก่อนจดค่า
  await settled(page)
  const before = await page.locator('.score-panel .score').innerText()
  await page.goto('/assignments/8/edit?step=grading')
  await page.getByLabel('ผลการทำงานของโปรแกรม (%)').fill('30')
  await page.getByLabel('โครงสร้างและแนวทาง (%)').fill('50')
  await page.getByRole('button', { name: 'ดูผลก่อนใช้' }).click()
  await expect(page.getByText('คะแนนเปลี่ยน 2 จาก 3 คน')).toBeVisible({ timeout: 25_000 })
  await expect(page.getByRole('row').filter({ hasText: 'พิมพ์ ตัวอย่าง' })).toContainText('เท่าเดิม')
  await page.goto('/submissions/16')
  await expect(page.locator('.score-panel .score')).toHaveText(before)
})

test('student sees where each point came from but not the hidden requirement', async ({ page }) => {
  await login(page, 'pat@example.com')
  await page.goto('/assignments/8')
  await expect(page.getByText('มีข้อกำหนดที่ไม่เปิดเผยอีก 1 ข้อ')).toBeVisible()
  await page.goto('/submissions/16')
  const parts = page.getByRole('region', { name: 'ที่มาของคะแนน' })
  await expect(parts).toContainText('ผ่าน 1 จาก 2 ชุด')
  await expect(parts).toContainText('ขาดลูป')
  await expect(parts).toContainText('ส่งช้า หัก 10%')
  await expect(parts).toContainText('ข้อกำหนดที่ไม่เปิดเผย')
  await expect(parts).toContainText('helper')
  await expect(page.locator('body')).not.toContainText('ห้ามเรียกใช้')
})

test('code that does not compile still earns points for its structure', async ({ page }) => {
  await login(page, 'pon@example.com')
  await page.goto('/submissions/15')
  const parts = page.getByRole('region', { name: 'ที่มาของคะแนน' })
  await expect(parts).toContainText('คอมไพล์ไม่ผ่าน จึงยังไม่ได้รัน')
  await expect(parts).toContainText('มีส่วนที่กำหนด 2 จาก 2 ข้อ')
  await expect(page.locator('.score-panel .score')).not.toHaveText(/^0/)
})
