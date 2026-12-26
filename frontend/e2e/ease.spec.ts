import { expect, test, type Page } from '@playwright/test'
import { expectAccessible, login, menu, NO_PERMISSION, PASSWORD, settled } from './helpers'

const logout = async (page: Page) => {
  await page.getByRole('button', { name: /^บัญชีของ/ }).click()
  await page.getByRole('button', { name: 'ออกจากระบบ' }).click()
  await expect(page.getByRole('heading', { name: 'เข้าสู่ระบบ' })).toBeVisible()
}

/** เข้าสู่ระบบจากหน้าที่แสดงอยู่ โดยไม่เปิดหน้า /login ใหม่ */
const signIn = async (page: Page, name: string) => {
  await page.getByLabel('อีเมล').fill(`${name}@example.com`)
  await page.getByLabel('รหัสผ่าน').fill(PASSWORD)
  await page.getByRole('button', { name: 'เข้าสู่ระบบ' }).click()
  await expect(page.getByRole('heading', { level: 1, name: 'ภาพรวม' })).toBeVisible()
  expect(new URL(page.url()).pathname).toBe('/')
  await expect(page.getByText(NO_PERMISSION)).toHaveCount(0)
}

test('everyone lands on the overview after the previous person left on an admin page', async ({ page }) => {
  await login(page, 'admin@example.com')
  for (const [path, next] of [['/users', 'demo'], ['/assignments/3?tab=schedule', 'nam'], ['/submissions', 'admin']]) {
    await page.goto(path)
    await settled(page)
    await logout(page)
    await signIn(page, next)
  }
  await expect(menu(page).filter({ hasText: 'ผู้ใช้' })).toHaveCount(1)
})

test('an expired session and a direct link also lead to the overview', async ({ page }) => {
  await login(page, 'admin@example.com')
  await page.goto('/users')
  await settled(page)
  await page.context().clearCookies()
  await menu(page).filter({ hasText: 'บันทึกการใช้งาน' }).click()
  await expect(page.getByRole('heading', { name: 'เข้าสู่ระบบ' })).toBeVisible()
  await signIn(page, 'nam')
  await page.context().clearCookies()
  await page.goto('/reports?assignment=3')
  await expect(page.getByRole('heading', { name: 'เข้าสู่ระบบ' })).toBeVisible()
  await signIn(page, 'demo')
})

test('unsent code stays with its owner after the session expires', async ({ page }) => {
  await login(page, 'nam@example.com')
  await page.evaluate(() => sessionStorage.setItem('oj:draft:test', 'my code'))
  const kept = () => page.evaluate(() => sessionStorage.getItem('oj:draft:test'))
  for (const [next, value] of [['nam', 'my code'], ['demo', null]] as const) {
    await page.context().clearCookies()
    await menu(page).filter({ hasText: 'รายวิชา' }).click()
    await expect(page.getByRole('heading', { name: 'เข้าสู่ระบบ' })).toBeVisible()
    await signIn(page, next)
    expect(await kept()).toBe(value)
  }
})

test('a tab left open by another account starts again as the new one', async ({ page, context }) => {
  await login(page, 'admin@example.com')
  await page.goto('/users')
  await settled(page)
  const other = await context.newPage()
  await other.goto('/')
  await logout(other)
  await signIn(other, 'demo')
  await page.evaluate(() => document.dispatchEvent(new Event('visibilitychange')))
  await expect(page.getByRole('heading', { level: 1, name: 'ภาพรวม' })).toBeVisible()
  await expect(menu(page).filter({ hasText: 'ผู้ใช้' })).toHaveCount(0)
})

test('a page without permission says why and offers pages that work', async ({ page }) => {
  await login(page, 'demo@example.com')
  await page.goto('/users')
  await expect(page.getByRole('heading', { name: NO_PERMISSION })).toBeVisible()
  await expect(page.locator('main')).toContainText('หน้านี้เปิดให้เฉพาะผู้ดูแลระบบ')
  await expectAccessible(page, '403')
  await page.getByRole('navigation', { name: 'หน้าที่เปิดได้' }).getByRole('link', { name: 'รายวิชา' }).click()
  await expect(page.getByRole('heading', { level: 1, name: 'รายวิชา' })).toBeVisible()
})

const ROWS: [string, string, RegExp][] = [
  ['admin', '/assignments', /\/assignments\/\d+$/], ['admin', '/users?role=student', /\/students\/\d+$/], ['admin', '/students', /\/students\/\d+$/],
  ['admin', '/submissions', /\/submissions\/\d+$/], ['admin', '/courses', /\/courses\/\d+$/], ['admin', '/courses/2', /\/sections\/\d+$/],
  ['admin', '/sections/3', /\/students\/\d+$/], ['admin', '/similarity', /\/similarity\/pairs\/\d+$/], ['admin', '/similarity/1', /\/similarity\/pairs\/\d+$/],
  ['admin', '/ai-checks', /\/submissions\/\d+$/], ['admin', '/assignments/3', /\/(submissions|students)\/\d+$/], ['admin', '/reports?assignment=3', /\/(submissions|students)\/\d+$/],
  ['admin', '/', /\/(submissions\?state|similarity|ai-checks)/], ['nam', '/assignments', /\/assignments\/\d+$/], ['nam', '/reports', /\/assignments\/\d+$/], ['nam', '/courses', /\/assignments\?course=\d+$/],
]

test('a click anywhere on a row opens it, in every list', async ({ page }) => {
  test.setTimeout(60_000)
  let who = ''
  for (const [name, path, target] of ROWS) {
    if (who !== name) {
      await page.context().clearCookies()
      await login(page, `${name}@example.com`)
      who = name
    }
    await page.goto(path)
    await settled(page)
    const row = page.locator('.open-row').first()
    await row.scrollIntoViewIfNeeded()
    const box = (await row.boundingBox())!
    await page.mouse.click(box.x + box.width - 10, box.y + 8) // มุมขวาบน ไม่มีลิงก์หรือปุ่ม
    await expect(page, path).toHaveURL(target)
  }
})

test('rows keep links, buttons, new tabs and copying working', async ({ page, context }) => {
  await page.setViewportSize({ width: 1440, height: 900 })
  await login(page, 'admin@example.com')
  await page.goto('/assignments?course=2')
  await settled(page)
  const row = page.locator('.open-row').nth(1)
  const cell = row.locator('td').nth(2)

  for (const how of [{ modifiers: ['Control'] }, { button: 'middle' }] as const) {
    const [tab] = await Promise.all([context.waitForEvent('page'), cell.click(how as Parameters<typeof cell.click>[0])])
    await expect(tab).toHaveURL(/\/assignments\/\d+$/)
    await tab.close()
  }
  await expect(page).toHaveURL(/course=2/)

  // ลากเลือกข้อความเพื่อคัดลอก
  const box = (await cell.boundingBox())!
  await page.mouse.move(box.x + 18, box.y + box.height / 2)
  await page.mouse.down()
  await page.mouse.move(box.x + 110, box.y + box.height / 2, { steps: 6 })
  await page.mouse.up()
  expect(await page.evaluate(() => getSelection()?.toString())).not.toBe('')
  await expect(page).toHaveURL(/course=2/)

  // ชี้แล้วแถวเด่นขึ้นโดยแถวอื่นไม่ขยับ
  const tops = () => page.locator('.open-row').evaluateAll((rows) => rows.map((item) => (item as HTMLElement).offsetTop))
  await page.mouse.move(5, 5)
  const before = await tops()
  const plainShadow = await row.evaluate((item) => getComputedStyle(item).boxShadow)
  await row.hover()
  await expect(row).not.toHaveCSS('box-shadow', plainShadow)
  // ไม่ขยาย ตัวหนังสือจึงคมและคอลัมน์ตรงกับแถวอื่น
  await expect(row).toHaveCSS('transform', 'none')
  const lefts = await page.locator('.open-row').evaluateAll((rows) => rows.map((item) => [...item.children].map((part) => part.getBoundingClientRect().left).join()))
  expect(new Set(lefts).size).toBe(1)
  await expect(row).toHaveCSS('cursor', 'pointer')
  expect(await tops()).toEqual(before)

  // คีย์บอร์ดใช้ลิงก์จริงในแถว
  await row.getByRole('link').first().focus()
  await page.keyboard.press('Enter')
  await expect(page).toHaveURL(/\/assignments\/\d+$/)

  // ปุ่มในแถวทำงานของตัวเอง และแถวที่ไม่มีอะไรให้เปิดไม่ตอบสนอง
  await page.goto('/users?role=student')
  await settled(page)
  await page.locator('.open-row').first().getByRole('button', { name: 'แก้ไข' }).click()
  await expect(page.getByRole('dialog', { name: 'แก้ไขบัญชี' })).toBeVisible()
  await expect(page).toHaveURL(/role=student/)
  for (const path of ['/users?role=teacher', '/audit-logs']) {
    await page.goto(path)
    await settled(page)
    await expect(page.locator('.open-row')).toHaveCount(0)
    await page.locator('tbody tr').first().hover()
    await expect(page.locator('tbody tr').first()).toHaveCSS('transform', 'none')
  }
})

test('tab numbers match the lists and filters can be removed one by one', async ({ page }) => {
  for (const who of ['admin', 'nam']) {
    await page.context().clearCookies()
    await login(page, `${who}@example.com`)
    await page.goto('/assignments')
    await settled(page)
    const tabs = page.getByRole('navigation', { name: 'สถานะงาน' }).getByRole('link')
    for (let i = 0; i < 4; i++) {
      await expect(tabs.nth(i).locator('.tab-count')).toHaveText(/\d/)
      const count = parseInt((await tabs.nth(i).locator('.tab-count').innerText()).replace(/\D+/, ''))
      await tabs.nth(i).click()
      await expect(tabs.nth(i)).toHaveAttribute('aria-current', 'page')
      if (count) await expect(page.locator('.list-total')).toHaveText(`ทั้งหมด ${count} งาน`)
      else await expect(page.getByText('ไม่มีงานที่ตรงกับตัวกรองนี้')).toBeVisible()
    }
  }
  await page.goto('/assignments')
  const box = page.getByRole('searchbox', { name: 'ค้นหาชื่องาน' })
  await box.fill('ผลบวก')
  await page.getByLabel('รายวิชา', { exact: true }).selectOption({ index: 1 })
  await expect(page.locator('.applied')).toContainText('ค้นหา “ผลบวก”')
  await expect(page.locator('.list-total')).toHaveText('ทั้งหมด 1 งาน')
  await page.getByRole('button', { name: /ค้นหา “ผลบวก”/ }).click()
  await expect(box).toHaveValue('')
  await expect(page).not.toHaveURL(/q=/)
  await expect(page).toHaveURL(/course=/)
  await page.getByRole('button', { name: 'ล้างตัวกรองทั้งหมด' }).click()
  await expect(page.locator('.applied')).toHaveCount(0)
  await expect(page).not.toHaveURL(/course=/)
})
