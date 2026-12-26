// 现成的告警页，在后台安装时由插件管理加载。站点也可以不用它，照 index.js 自己写
import { h } from 'vue'
import { alertsPlugin, createAlerts } from './index.js'
import { ago, inZone, page, stamp } from './parts.js'

export const createPage = host => {
  inZone(host)
  const alerts = createAlerts(host)
  const load = async ({ s }) => { [s.now, s.past] = await Promise.all([alerts.list(), alerts.past()]) }
  const hush = (k, t, hours) => async () => { await alerts.quiet(t.key, hours); await load(k); k.say(hours ? `${hours} 小时内暂停提醒` : '已恢复提醒') }
  return page('alerts', '告警', {
    state: { now: [], past: [] }, load, fresh: true,
    view: k => [
      k.s.now.length ? h('ul', k.s.now.map(t => k.row(t.key, t.text, [`${ago(t.since)}开始`, t.quiet && `${stamp(t.quiet)} 前暂停提醒`], host.can('alerts:quiet')
        ? t.quiet ? [k.act('恢复提醒', hush(k, t, 0))] : [k.act('暂停提醒 1 天', hush(k, t, 24)), k.act('暂停提醒 7 天', hush(k, t, 168))] : []))) : k.none('暂无告警'),
      k.s.past.length > 0 && [h('h3', '最近恢复'), h('ul', k.s.past.map((t, i) => k.row(i, t.text, `${stamp(t.since)} 到 ${stamp(t.ended)}`)))]
    ]
  })
}

/** 现在有哪些问题，放在首页、侧边栏这些地方。放在每页最上面时，没有问题就不出现 */
export const createNow = host => {
  const alerts = createAlerts(host)
  return page('alerts', '待处理告警', {
    small: true, state: { now: [] }, fresh: true, every: 300e3, again: () => host.changed?.('/alerts'),
    load: async ({ s }) => { s.now = (await alerts.list()).filter(t => !t.quiet || t.quiet < Date.now()) },
    view: k => k.s.now.length ? [
      h('ul', k.s.now.map(t => k.row(t.key, t.text, `${ago(t.since)}开始`))),
      host.go && h('div', { class: 'acts' }, k.button('查看告警', () => { k.shut(); host.go('/alerts') }))
    ] : !k.strip && k.none('暂无告警')
  })
}

export default host => alertsPlugin({
  blocks: [
    { id: 'all', path: '/alerts', title: '告警', component: createPage(host), fits: ['page', 'settings'], perm: 'alerts:read' },
    { id: 'now', title: '待处理告警', component: createNow(host), fits: ['home', 'side', 'notice', 'dialog'], at: ['home'], perm: 'alerts:read', order: 20 }
  ]
})
