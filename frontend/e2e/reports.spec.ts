import { expect, test } from '@playwright/test'
import { readFile } from 'node:fs/promises'
import { expectAccessible, login, menu, settled } from './helpers'

test('teacher reads a report, filters it and downloads both files', async ({ page }) => {
  await login(page, 'sim@example.com')
  await menu(page).filter({ hasText: 'รายงาน' }).click()
  await expect(page.getByRole('heading', { name: 'รายงาน', exact: true })).toBeVisible()
  await expect(page.getByLabel('งาน', { exact: true })).toHaveValue('7')
  await settled(page)
  const filter = page.getByLabel('การส่ง', { exact: true })
  await expect(filter).toContainText('ส่งแล้ว (5 คน)')
  await expect(page.locator('table.rows tbody tr')).toHaveCount(5)
  await filter.selectOption('late')
  await expect(page.getByText('ไม่มีนักศึกษาในรายการนี้')).toBeVisible()
  await expect(page.getByRole('heading', { name: 'ความคล้ายของโค้ด' })).toBeVisible()

  for (const [name, end, magic] of [['Excel', 'xlsx', 'PK'], ['PDF', 'pdf', '%PDF']]) {
    await page.getByRole('button', { name: `สร้าง ${name}` }).click()
    const ready = page.getByRole('button', { name: `ดาวน์โหลด ${name} สถิติของคะแนนสอบ` })
    await expect(ready).toBeVisible({ timeout: 30_000 })
    const waiting = page.waitForEvent('download')
    await ready.click()
    const file = await waiting
    expect(file.suggestedFilename()).toBe(`สถิติของคะแนนสอบ.${end}`)
    expect((await readFile(await file.path())).subarray(0, magic.length).toString()).toBe(magic)
  }
  await expectAccessible(page, 'report with files')
})

test('the dashboard shows the same totals as the report', async ({ page }) => {
  await login(page, 'sim@example.com')
  await settled(page)
  const share = page.locator('.first-look .share').first()
  const board = await share.innerText()
  await page.getByRole('link', { name: 'ดูรายงาน' }).click()
  await expect(page.locator('.split .share').first()).toBeVisible()
  const report = await page.locator('.split .share').first().innerText()
  const numbers = (text: string) => text.match(/\d+/g)
  expect(numbers(board)).toEqual(numbers(report))
})

test('student sees and exports only their own results', async ({ page }) => {
  await login(page, 'one@example.com')
  await page.goto('/reports')
  await expect(page.getByRole('heading', { name: 'ผลของฉัน' })).toBeVisible()
  await expect(page.locator('table.rows tbody tr')).toHaveCount(1)
  await expect(page.getByText('ความคล้าย')).toHaveCount(0)
  await page.getByRole('button', { name: 'สร้าง Excel' }).click()
  await expect(page.getByRole('button', { name: /^ดาวน์โหลด Excel/ })).toBeVisible({ timeout: 30_000 })
})

test('the bell counts, opens the right page and can be cleared', async ({ page }) => {
  await login(page, 'three@example.com')
  await settled(page)
  const bell = page.getByRole('button', { name: /^การแจ้งเตือน/ })
  await expect(bell).toHaveAccessibleName(/ยังไม่อ่าน \d+ รายการ/)
  const before = Number((await bell.getAttribute('aria-label'))!.match(/\d+/)![0])
  await bell.click()
  await expectAccessible(page, 'open bell')
  await page.getByRole('link', { name: /^ผลตรวจออกแล้ว/ }).click()
  await expect(page).toHaveURL(/\/submissions\/\d+$/)
  if (before > 1) await expect(bell).toHaveAccessibleName(`การแจ้งเตือน ยังไม่อ่าน ${before - 1} รายการ`)
  await bell.click()
  await page.getByRole('link', { name: 'ดูทั้งหมด' }).click()
  await expect(page.getByRole('heading', { name: 'การแจ้งเตือน' })).toBeVisible()
  await page.getByRole('main').getByRole('button', { name: 'อ่านทั้งหมดแล้ว' }).click()
  await expect(bell).toHaveAccessibleName('การแจ้งเตือน')
  await expect(page.locator('.notice.unread')).toHaveCount(0)
})

test('admin changes a setting and it is logged', async ({ page }) => {
  await login(page, 'admin@example.com')
  await page.goto('/settings')
  const days = page.getByLabel('เก็บไฟล์รายงานไว้กี่วัน')
  await expect(days).toHaveValue('7')
  await days.fill('99')
  await page.getByRole('button', { name: 'บันทึก' }).click()
  expect(await days.evaluate((input: HTMLInputElement) => input.validity.rangeOverflow)).toBe(true)
  await days.fill('14')
  await page.getByRole('button', { name: 'บันทึก' }).click()
  await expect(page.getByText('บันทึกการตั้งค่าแล้ว')).toBeVisible()
  await page.reload()
  await expect(days).toHaveValue('14')
  await page.goto('/audit-logs?')
  await expect(page.getByText('จำนวนวันที่เก็บไฟล์รายงาน จาก 7 เป็น 14')).toBeVisible()
})
