import { expect, test, type Page } from '@playwright/test'
import { expectAccessible, expectNoSideScroll, login, NO_PERMISSION, settled } from './helpers'

// ผลในชุดนี้เป็นค่าสมมติจาก backend/tests/e2e_server.py ไม่ได้มาจากตัวประเมินจริง
const panel = (page: Page) => page.locator('.ai-panel')

test('the AI card opens exactly the submissions it counts, for each role', async ({ page }) => {
  for (const [who, least] of [['admin', 3], ['sim', 1], ['kru', 1]] as const) {
    await page.context().clearCookies()
    await login(page, `${who}@example.com`)
    await settled(page)
    const tile = page.locator('.due > li').filter({ hasText: 'โค้ดที่คล้าย AI เขียนมาก' })
    await expect(tile).toContainText('ค่าประมาณ ไม่ใช่หลักฐาน')
    const count = parseInt(await tile.locator('b').innerText())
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
  await expect(page.locator('tbody tr').filter({ hasText: 'จันทร์เจ้า' })).toContainText('ยังเทียบไม่ได้')
  // เหตุผลรวมอยู่เหนือตารางครั้งเดียว ของแต่ละคนอยู่ในคำใบ้และหน้าการส่ง
  await expect(page.getByText('มีงานก่อนหน้าในภาษาเดียวกันไม่ถึง 3 งาน')).toHaveCount(1)
  await expect(page.locator('tbody tr').filter({ hasText: 'จันทร์เจ้า' }).locator('[title^="ยังเทียบไม่ได้: "]')).toBeVisible()
  await expect(page.locator('tbody')).not.toContainText('%')
  await expect(page.locator('thead')).toContainText('ค่าประมาณ')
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
  // บอกว่าตรวจอะไรแล้วและขาดอะไร และไม่ชวนให้เข้าใจว่าไม่ได้ใช้ AI
  await expect(panel(page)).toContainText('ไม่พบ')
  await expect(panel(page)).toContainText('ยังเทียบไม่ได้')
  await expect(panel(page)).toContainText('การไม่พบอะไรไม่ได้แปลว่าไม่ได้ใช้ AI')
  await expect(panel(page)).not.toContainText('%')
  await panel(page).getByRole('button', { name: 'ตรวจการใช้ AI อีกครั้ง' }).click()
  await expect(panel(page)).toContainText('กำลังรอตรวจ')
  await expect(panel(page).getByRole('button', { name: 'ตรวจการใช้ AI อีกครั้ง' })).toBeEnabled({ timeout: 30_000 })
  await page.goto('/')
  await settled(page)
  await expect(page.locator('.checklist')).not.toContainText('โค้ดที่คล้าย AI เขียนมาก')
  const item = page.locator('.calm > li').filter({ hasText: 'พบข้อความจากการคุยกับ AI' })
  await expect(item.locator('b')).toHaveText('0 รายการ')
  await item.getByRole('link').click()
  await expect(page).toHaveURL(/\/ai-checks$/)
  await page.getByLabel('ระดับ', { exact: true }).selectOption('traces')
  await expect(page.locator('main')).toContainText('ระบบไม่แสดงเปอร์เซ็นต์ เพราะวัดแล้วยังไม่แม่นพอ')
  await expect(page.locator('main')).toContainText('ยังไม่พบข้อความจากการคุยกับ AI ในรายการที่ตรวจแล้ว')
  // ไม่มีตัวประเมินก็ไม่มีคอลัมน์และตัวกรองของค่าประมาณ
  await page.getByLabel('ระดับ', { exact: true }).selectOption('')
  await expect(page.locator('thead')).toContainText('งาน')
  await expect(page.locator('thead')).not.toContainText('ค่าประมาณ')
  await expect(page.getByLabel('ระดับ', { exact: true }).locator('option')).toHaveCount(4)
})

const counts = (submitted: number, traces: number, untraced: number, waiting = 0) =>
  ({ submitted, traces, untraced, waiting, unrated: traces + untraced, high: 0, some: 0, low: 0 })

test('the overview says what has been checked and never shows zero before a check', async ({ page }) => {
  await login(page, 'admin@example.com')
  let ai = counts(135, 0, 0)
  await page.route('**/api/dashboard', async (route) => {
    const response = await route.fetch()
    await route.fulfill({ response, json: { ...await response.json(), ai } })
  })
  for (const [now, list, label, value, note, to] of [
    [counts(135, 0, 0), '.due', 'ยังไม่ได้ตรวจการใช้ AI', '135 รายการ', 'เปิดเพื่อสั่งตรวจทั้งหมดในครั้งเดียว', '/ai-checks'],
    [counts(135, 0, 13), '.due', 'ยังไม่ได้ตรวจการใช้ AI', '122 รายการ', 'ตรวจแล้ว 13 จาก 135 ยังไม่พบข้อความจาก AI เปิดเพื่อสั่งตรวจที่เหลือ', '/ai-checks'],
    [counts(135, 0, 0, 135), '.calm', 'พบข้อความจากการคุยกับ AI', 'กำลังตรวจ 135 รายการ', '', '/ai-checks'],
    [counts(135, 2, 11), '.due', 'พบข้อความจากการคุยกับ AI', '2 รายการ', 'ตรวจแล้ว 13 จาก 135 ยังไม่ได้ตรวจ 122', '/ai-checks?level=traces'],
    [counts(135, 2, 133), '.due', 'พบข้อความจากการคุยกับ AI', '2 รายการ', 'ตรวจครบ 135 รายการแล้ว', '/ai-checks?level=traces'],
    [counts(135, 0, 135), '.calm', 'พบข้อความจากการคุยกับ AI', '0 รายการ', '', '/ai-checks'],
  ] as const) {
    ai = now
    await page.goto('/')
    await settled(page)
    const item = page.locator(`${list} > li`).filter({ hasText: 'AI' })
    await expect(item.getByRole('link')).toHaveText(label)
    await expect(item.locator('b')).toHaveText(value)
    if (note) await expect(item.locator('small')).toHaveText(note)
    await expect(item.getByRole('link')).toHaveAttribute('href', to)
  }
})

test('no card is left alone on a row and numbers line up, for each role', async ({ page }) => {
  for (const who of ['admin', 'sim', 'one']) {
    await page.context().clearCookies()
    await login(page, `${who}@example.com`)
    for (const width of [1440, 820, 390]) {
      await page.setViewportSize({ width, height: 900 })
      await page.goto('/')
      await settled(page)
      const rows = await page.locator('.tiles').evaluate((list) => {
        const found = new Map<number, { numbers: number[]; wide: boolean }>()
        for (const tile of list.children) {
          const box = tile.getBoundingClientRect()
          const row = found.get(Math.round(box.top)) ?? { numbers: [], wide: false }
          const number = tile.querySelector('.number')!.getBoundingClientRect()
          row.numbers.push((number.top + number.bottom) / 2)
          row.wide = box.width > list.getBoundingClientRect().width * 0.9
          found.set(Math.round(box.top), row)
        }
        return [...found.values()]
      })
      for (const row of rows) {
        expect(row.numbers.length > 1 || row.wide, `${who} ${width}`).toBe(true)
        expect(Math.max(...row.numbers) - Math.min(...row.numbers), `${who} ${width}`).toBeLessThan(2)
      }
      await expectNoSideScroll(page)
      await expectAccessible(page, `${who} home ${width}`)
    }
  }
})

test('the results are readable at every width', async ({ page }) => {
  await login(page, 'sim@example.com')
  for (const path of ['/assignments/7?tab=ai', '/ai-checks', '/submissions/8']) for (const width of [1440, 1000, 820, 390]) {
    await page.setViewportSize({ width, height: 900 })
    await page.goto(path)
    await settled(page)
    await expectNoSideScroll(page)
    await expectAccessible(page, `${path} ${width}`)
    if (path === '/submissions/8') continue
    // ชื่อไม่ถูกบีบจนขึ้นบรรทัดใหม่ทีละตัวอักษร
    const name = await page.locator('tbody tr').first().getByRole('link').first().boundingBox()
    expect(name!.width, `${path} ${width}`).toBeGreaterThan(40)
  }
})

test('everything not checked can be started from one place', async ({ page }) => {
  await login(page, 'admin@example.com')
  // ใช้คำตอบสมมติ ผลในฐานข้อมูลของชุดนี้จึงไม่เปลี่ยน
  const works = [{ ...counts(5, 0, 1), assignment_id: 7, title: 'งาน', course_id: 1, course_code: 'X', course_name: 'Y' }]
  let summary = { ...counts(5, 0, 1), assignments: works }
  await page.route('**/api/ai-checks/summary', (route) => route.fulfill({ json: summary }))
  await page.route('**/api/ai-checks', async (route) => {
    if (route.request().method() !== 'POST') return route.continue()
    summary = { ...counts(5, 0, 1, 4), assignments: works }
    await route.fulfill({ status: 201, json: { queued: 4 } })
  })
  await page.goto('/ai-checks')
  await expect(page.locator('main')).toContainText('ยังไม่ได้ตรวจ 4 รายการจากทุกงาน')
  await page.getByRole('button', { name: 'ตรวจทุกงานที่ยังไม่ได้ตรวจ' }).click()
  await expect(page.locator('main')).toContainText('กำลังตรวจอีก 4 รายการ')
  await expect(page.getByRole('button', { name: 'ตรวจทุกงานที่ยังไม่ได้ตรวจ' })).toHaveCount(0)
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
  await expect(page.locator('main')).toContainText('อาจารย์อาจใช้ระบบช่วยดู')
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
