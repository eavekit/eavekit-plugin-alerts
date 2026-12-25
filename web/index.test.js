import assert from 'node:assert/strict'
import { test } from 'node:test'
import { alertsPlugin, createAlerts } from './index.js'

test('报名字、版本和菜单', () => {
  assert.deepEqual(alertsPlugin({ menus: [{ path: '/alerts' }] }), { name: 'alerts', protocol: '0.1', requires: [], menus: [{ path: '/alerts' }] })
})
test('取出问题', async () => {
  const items = [{ text: '硬盘快满', since: 1 }]
  assert.deepEqual(await createAlerts({ api: { get: async path => path === '/alerts' && { items } } }).list(), items)
})
test('先别提醒', async () => {
  const sent = []
  await createAlerts({ api: { post: async (...what) => sent.push(what) } }).quiet('disk', 24)
  assert.deepEqual(sent, [['/alerts/quiet', { key: 'disk', hours: 24 }]])
})
