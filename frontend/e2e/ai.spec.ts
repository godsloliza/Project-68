import { expect, test, type Page } from '@playwright/test'
import { login, NO_PERMISSION, settled } from './helpers'

// ผลในชุดนี้เป็นค่าสมมติจาก backend/tests/e2e_server.py ไม่ได้มาจากตัวประเมินจริง
const panel = (page: Page) => page.locator('.ai-panel')

test('the AI card opens exactly the submissions it counts, for each role', async ({ page }) => {
  for (const [who, least] of [['admin', 3], ['sim', 1], ['kru', 1]] as const) {
    await page.context().clearCookies()
    await login(page, `${who}@example.com`)
    await settled(page)
    const tile = page.locator('.tile').filter({ hasText: 'โค้ดที่คล้าย AI เขียนมาก' })
    await expect(tile).toContainText('ค่าประมาณ ไม่ใช่หลักฐาน')
    const count = parseInt(await tile.locator('dd').innerText())
    expect(count).toBeGreaterThanOrEqual(least)
    await tile.getByRole('link').focus()
    await page.keyboard.press('Enter')
    await expect(page.locator('.list-total')).toHaveText(`ทั้งหมด ${count} รายการ`)
    await expect(page.locator('main')).toContainText('เป็นค่าประมาณ ไม่ใช่หลักฐาน')
  }
})

test('a teacher reads the reasons, filters, and records a review', async ({ page }) => {
  await login(page, 'sim@example.com')
  await page.goto('/assignments/7?tab=ai')
  await expect(page.getByText('ห้ามใช้ AI', { exact: false }).first()).toBeVisible()
  await page.setViewportSize({ width: 390, height: 844 })
  await page.reload()
  await expect(page.getByRole('link', { name: 'การใช้ AI', exact: true })).toBeInViewport({ ratio: 0.9 })
  await page.setViewportSize({ width: 1440, height: 900 })
  await expect(page.getByText('ดาวเหนือ')).toHaveCount(0) // กลุ่มของอาจารย์คนอื่น
  await page.getByLabel('ระดับ', { exact: true }).selectOption('unrated')
  await expect(page.locator('tbody tr').filter({ hasText: 'จันทร์เจ้า' })).toContainText('โค้ดสั้นเกินไปที่จะประเมิน')
  await expect(page.locator('tbody')).not.toContainText('%')
  await page.getByLabel('ระดับ', { exact: true }).selectOption('high')
  await page.getByRole('link', { name: /^ดูโค้ด/ }).first().click()
  await expect(panel(page)).toContainText('93%')
  await expect(panel(page)).toContainText('ตัวดำเนินการที่เว้นวรรคสองข้าง 98%')
  await expect(panel(page)).toContainText("Here's the solution code")
  const score = await page.locator('.score-panel').innerText()
  await panel(page).getByRole('button', { name: 'บันทึกผลการพิจารณา' }).click()
  const dialog = page.getByRole('dialog')
  await dialog.getByLabel('ควรคุยกับนักศึกษา').check()
  await dialog.getByLabel('บันทึก', { exact: true }).fill('ถามวิธีคิดในคาบหน้า')
  await dialog.getByRole('button', { name: 'บันทึก' }).click()
  await expect(panel(page)).toContainText('ถามวิธีคิดในคาบหน้า')
  await page.reload()
  await expect(panel(page)).toContainText('ควรคุยกับนักศึกษา')
  expect(await page.locator('.score-panel').innerText()).toBe(score)
})

test('without a measured model there is a reason instead of a number', async ({ page }) => {
  await login(page, 'demo@example.com')
  await page.goto('/submissions/5')
  await expect(panel(page)).toContainText('ข้อมูลไม่พอที่จะประเมิน')
  await expect(panel(page)).not.toContainText('%')
  await panel(page).getByRole('button', { name: 'ประเมินใหม่' }).click()
  await expect(panel(page)).toContainText('กำลังรอประเมิน')
  await expect(panel(page).getByRole('button', { name: 'ประเมินใหม่' })).toBeEnabled({ timeout: 30_000 })
  await page.goto('/')
  await expect(page.locator('.tile').filter({ hasText: 'โค้ดที่คล้าย AI เขียนมาก' })).toHaveCount(0)
  const tile = page.locator('.tile').filter({ hasText: 'พบข้อความจากการคุยกับ AI' })
  await settled(page)
  expect(parseInt(await tile.locator('dd').innerText())).toBe(0)
  await tile.getByRole('link').click()
  await expect(page).toHaveURL(/level=traces/)
  await expect(page.locator('main')).toContainText('ระบบไม่แสดงเปอร์เซ็นต์ เพราะวัดแล้วยังไม่แม่นพอ')
})

test('work that allows AI is not shown as a warning', async ({ page }) => {
  await login(page, 'kru@example.com')
  await page.goto('/submissions/14')
  await expect(panel(page)).toContainText('งานนี้ใช้ AI ได้')
  await expect(panel(page).locator('.badge-x')).not.toHaveClass(/warn/)
})

test('a student sees the rule for the work but never a result', async ({ page }) => {
  await login(page, 'one@example.com')
  await page.goto('/assignments/7')
  await expect(page.locator('main')).toContainText('งานนี้ห้ามใช้ AI ช่วยเขียนโค้ด')
  await expect(page.locator('main')).toContainText('อาจารย์อาจใช้ระบบประเมิน')
  await page.goto('/submissions/8')
  await settled(page)
  await expect(panel(page)).toHaveCount(0)
  await page.goto('/ai-checks')
  await expect(page.locator('main')).toContainText(NO_PERMISSION)
})

test('the rule is set on the assignment form and kept', async ({ page }) => {
  await login(page, 'demo@example.com')
  await page.goto('/assignments/5/edit')
  await page.getByLabel('ใช้ AI ได้ แต่ต้องแจ้ง').check()
  await page.getByRole('button', { name: 'บันทึกและไปต่อ' }).click()
  await expect(page).toHaveURL(/step=schedule/)
  await page.goto('/assignments/5/edit')
  await expect(page.getByLabel('ใช้ AI ได้ แต่ต้องแจ้ง')).toBeChecked()
})
