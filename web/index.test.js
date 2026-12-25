import assert from 'node:assert/strict'
import { register } from 'node:module'
import { test } from 'node:test'

// 检查时不装 eavekit-web，给最小的替身。认不认得由框架那边拿真的再查一遍
const stub = 'data:text/javascript,' + encodeURIComponent('export const definePlugin = x => x')
register('data:text/javascript,' + encodeURIComponent(`export const resolve = (name, at, next) => name === 'eavekit-web' ? { url: ${JSON.stringify(stub)}, shortCircuit: true } : next(name, at)`))
const { alertsPlugin, createAlerts } = await import('./index.js')

test('报名字、版本和菜单', () => {
  assert.deepEqual(alertsPlugin({ blocks: [{ path: '/alerts' }] }), { name: 'alerts', protocol: '0.1', blocks: [{ path: '/alerts' }] })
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
