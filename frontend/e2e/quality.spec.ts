import { expect, test } from '@playwright/test'
import { expectAccessible, expectNoSideScroll, expectNoStrayScrollbar, login, settled } from './helpers'

// ทุกหน้า: ตรวจการเข้าถึงด้วย axe ทั้งจอใหญ่และมือถือ และต้องไม่เลื่อนไปด้านข้างที่ 360 px
const PAGES: Record<string, string[]> = {
  admin: ['/', '/users', '/users?role=student', '/students', '/similarity', '/ai-checks', '/submissions?state=failed', '/users/import', '/courses', '/courses/1', '/sections/1', '/assignments', '/submissions', '/audit-logs', '/settings', '/reports', '/notifications', '/profile', '/nope'],
  demo: ['/', '/courses/2', '/sections/3', '/assignments', '/assignments/new', '/assignments/3', '/assignments/3?tab=problem', '/assignments/3?tab=schedule',
    '/assignments/3/edit', '/assignments/3/edit?step=schedule', '/assignments/3/edit?step=cases', '/assignments/6/edit?step=review', '/submissions', '/submissions/4', '/submissions/5', '/submissions/6', '/submissions/7', '/reports?assignment=3', '/reports?assignment=2&section=3', '/notifications'],
  lom: ['/', '/reports', '/notifications', '/assignments/2', '/submissions/5', '/submissions/6'],
  nam: ['/', '/courses', '/assignments', '/assignments/2', '/assignments/3', '/assignments/2/submit', '/assignments/3/submit', '/submissions', '/submissions/4', '/submissions/7', '/users'],
  kru: ['/students/22', '/assignments/8', '/assignments/8?tab=problem', '/assignments/8?tab=ai', '/submissions/14', '/assignments/8/edit?step=grading', '/assignments/8/edit?step=review', '/submissions/15', '/submissions/16', '/reports?assignment=8'],
  pat: ['/assignments/8', '/submissions/16'],
  sim: ['/ai-checks?level=high', '/assignments/7?tab=ai', '/submissions/8', '/submissions/12', '/similarity', '/similarity?level=none', '/students?sent=true', '/assignments/7?tab=similarity', '/similarity/1', '/similarity/pairs/1', '/reports', '/'],
  student: ['/', '/courses', '/assignments', '/submissions', '/reports', '/notifications'], // ยังไม่มีข้อมูล
}

for (const [name, paths] of Object.entries(PAGES)) {
  for (const width of [1440, 360]) {
    test(`${name} pages are accessible at ${width}`, async ({ page }) => {
      test.setTimeout(60_000)
      await page.setViewportSize({ width, height: 900 })
      await login(page, `${name}@example.com`)
      for (const path of paths) {
        await page.goto(path)
        await settled(page)
        await expectNoSideScroll(page)
        await expectNoStrayScrollbar(page, `${path} at ${width}`)
        await expectAccessible(page, `${path} at ${width}`)
      }
    })
  }
}

test('login, menus and dialogs are accessible', async ({ page }) => {
  await page.goto('/login')
  await expectAccessible(page, 'login')
  await page.setViewportSize({ width: 360, height: 740 })
  await expectNoSideScroll(page)
  await expectAccessible(page, 'login on a phone')
  await login(page, 'demo@example.com')
  await settled(page)
  await page.getByRole('button', { name: 'เปิดเมนู' }).click()
  await page.waitForTimeout(250) // เมนูเลื่อนเข้ามาให้เสร็จก่อนวัดสี
  await expectAccessible(page, 'phone menu')
  await page.keyboard.press('Escape')
  await page.getByRole('button', { name: /^บัญชีของ/ }).click()
  await expect(page.getByRole('link', { name: 'บัญชีของฉัน' })).toBeVisible()
  await expectAccessible(page, 'account menu')
  await page.goto('/assignments/3/edit?step=cases')
  await page.getByRole('button', { name: 'เพิ่มชุดทดสอบ' }).click()
  await page.waitForTimeout(250)
  await expectAccessible(page, 'ชุดทดสอบ dialog')
  await expectNoSideScroll(page)
  await page.goto('/submissions/4')
  await page.getByRole('button', { name: 'แก้คะแนนและความเห็น' }).click()
  await page.waitForTimeout(250)
  await expectAccessible(page, 'grade dialog')
  await expectNoSideScroll(page)
})

test('the code editor does not trap the keyboard', async ({ page }) => {
  await login(page, 'nam@example.com')
  await page.goto('/assignments/3/submit')
  await page.getByRole('button', { name: 'เขียนหรือวางโค้ด' }).click()
  const editor = page.getByRole('textbox', { name: /โค้ดภาษา/ })
  await editor.focus()
  await page.keyboard.press('Escape')
  await page.keyboard.press('Tab')
  await expect(page.getByRole('button', { name: 'ตรวจรายการก่อนส่ง' })).toBeFocused()
})

test('tabs still scroll sideways on a very narrow screen', async ({ page }) => {
  await page.setViewportSize({ width: 240, height: 700 })
  await login(page, 'demo@example.com')
  await page.goto('/assignments')
  await settled(page)
  const tabs = page.getByRole('navigation', { name: 'สถานะงาน' })
  const last = tabs.getByRole('link').last()
  await expect(last).not.toBeInViewport({ ratio: 1 })
  await tabs.getByRole('link').first().focus()
  for (let i = await tabs.getByRole('link').count(); i > 1; i--) await page.keyboard.press('Tab')
  await expect(last).toBeFocused()
  await expect(last).toBeInViewport({ ratio: 0.99 })
  await expect(last).toHaveCSS('outline-style', 'solid')
  await expectNoStrayScrollbar(page, 'narrow tabs')
})

test('ป้ายระบบสาธิตขึ้นเฉพาะเมื่อ API บอกว่าเป็นโหมดสาธิต', async ({ page }) => {
  const health = page.waitForResponse('**/api/health')
  await page.goto('/login')
  await health
  await expect(page.getByRole('button', { name: 'เข้าสู่ระบบ' })).toBeVisible()
  await expect(page.getByText('ระบบสาธิต')).toHaveCount(0)

  await page.route('**/api/health', (route) => route.fulfill({ json: { status: 'ok', demo: true } }))
  await page.reload()
  await expect(page.getByText('ระบบสาธิต')).toBeVisible()
  await expectAccessible(page, 'หน้าเข้าสู่ระบบของระบบสาธิต')
})
