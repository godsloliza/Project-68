import AxeBuilder from '@axe-core/playwright'
import { expect, type Page } from '@playwright/test'

export const PASSWORD = 'e2e only password' // ตรงกับ backend/tests/e2e_server.py

export async function login(page: Page, email: string, password = PASSWORD) {
  await page.goto('/login')
  await page.getByLabel('อีเมล').fill(email)
  await page.getByLabel('รหัสผ่าน').fill(password)
  await page.getByRole('button', { name: 'เข้าสู่ระบบ' }).click()
  await expect(page.getByRole('button', { name: /^บัญชีของ/ })).toBeVisible()
}

export const menu = (page: Page) => page.getByRole('navigation', { name: 'เมนูหลัก' }).getByRole('link')

export async function setFirstPassword(page: Page, temporary: string, landing = 'ภาพรวม') {
  await expect(page.getByRole('heading', { name: 'ตั้งรหัสผ่านใหม่' })).toBeVisible()
  await page.getByLabel('รหัสผ่านชั่วคราว').fill(temporary)
  await page.getByLabel('รหัสผ่านใหม่', { exact: true }).fill(PASSWORD)
  await page.getByLabel('รหัสผ่านใหม่อีกครั้ง').fill(PASSWORD)
  await page.getByRole('button', { name: 'เปลี่ยนรหัสผ่าน' }).click()
  await expect(page.getByRole('heading', { name: landing })).toBeVisible()
}

/** หน้าต้องไม่เลื่อนไปด้านข้าง */
export async function expectNoSideScroll(page: Page) {
  const extra = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth)
  expect(extra).toBe(0)
}

/** กล่องที่ล้นเพียงไม่กี่พิกเซลทำให้เกิดแถบเลื่อนที่ไม่มีอะไรให้เลื่อน */
export async function expectNoStrayScrollbar(page: Page, what: string) {
  const stray = await page.evaluate(() => [...document.querySelectorAll<HTMLElement>('body *')].flatMap((box) => {
    const { overflowX, overflowY } = getComputedStyle(box)
    const slips = (mode: string, extra: number) => /auto|scroll/.test(mode) && extra > 0 && extra <= 8
    const [x, y] = [box.scrollWidth - box.clientWidth, box.scrollHeight - box.clientHeight]
    return slips(overflowX, x) || slips(overflowY, y) ? [`${box.tagName}.${box.className} x${x} y${y}`] : []
  }))
  expect.soft(stray, what).toEqual([])
}

export const NO_PERMISSION = 'บัญชีนี้ไม่มีสิทธิ์เปิดหน้านี้'

/** ตรวจการเข้าถึงระดับ WCAG 2.2 AA */
export async function expectAccessible(page: Page, what: string) {
  const { violations } = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa']).analyze()
  expect.soft(violations.map((item) => `${item.id}: ${item.nodes.map((node) => node.target.join(' ')).join(', ')}`), what).toEqual([])
}

export async function settled(page: Page) {
  await expect(page.getByRole('heading', { level: 1 })).toBeVisible()
  await expect(page.getByText('กำลังโหลดข้อมูล')).toHaveCount(0)
  await still(page)
}

/** เลื่อนให้ AOS แสดงครบ แล้วรอให้การเคลื่อนไหวที่มีวันจบเล่นจบ ค่าสีที่ axe อ่านจึงเป็นค่าจริง */
export async function still(page: Page) {
  await page.evaluate(async () => {
    const pause = (ms: number) => new Promise((done) => setTimeout(done, ms))
    for (let y = 0; y < document.documentElement.scrollHeight; y += innerHeight * 0.8) {
      scrollTo({ top: y, behavior: 'instant' })
      await pause(120)
    }
    scrollTo({ top: 0, behavior: 'instant' })
    await pause(120)
  })
  await page.waitForFunction(() => document.getAnimations().every((item) => item.playState !== 'running' || item.effect?.getComputedTiming().iterations === Infinity))
}
