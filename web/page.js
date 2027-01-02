// 现成的告警页，在后台安装时由插件管理加载。站点也可以不用它，照 index.js 自己写
import { h } from 'vue'
import { alertsPlugin, createAlerts } from './index.js'
import { ago, inZone, page, stamp } from './parts.js'
import { words } from './text.js'

export const createPage = host => {
  inZone(host)
  const alerts = createAlerts(host), t = words(host)
  const load = async ({ s }) => { [s.now, s.past] = await Promise.all([alerts.list(), alerts.past()]) }
  const hush = (k, x, hours) => async () => { await alerts.quiet(x.key, hours); await load(k); k.say(hours ? t('paused', { n: hours }) : t('resumed')) }
  return page('alerts', () => t('page.title'), {
    state: { now: [], past: [] }, load, fresh: true,
    view: k => [
      k.s.now.length ? h('ul', k.s.now.map(x => k.row(x.key, x.text, [t('since', { ago: ago(x.since) }), x.quiet && t('until', { at: stamp(x.quiet) })], host.can('alerts:quiet')
        ? x.quiet ? [k.act(t('resume'), hush(k, x, 0))] : [k.act(t('pause.day'), hush(k, x, 24)), k.act(t('pause.week'), hush(k, x, 168))] : []))) : k.none(t('none')),
      k.s.past.length > 0 && [h('h3', t('past')), h('ul', k.s.past.map((x, i) => k.row(i, x.text, t('span', { from: stamp(x.since), to: stamp(x.ended) }))))]
    ]
  })
}

/** 现在有哪些问题，放在首页、侧边栏这些地方。放在每页最上面时，没有问题就不出现 */
export const createNow = host => {
  const alerts = createAlerts(host), t = words(host)
  return page('alerts', () => t('now.title'), {
    small: true, state: { now: [] }, fresh: true, every: 300e3, again: () => host.changed?.('/alerts'),
    load: async ({ s }) => { s.now = (await alerts.list()).filter(x => !x.quiet || x.quiet < Date.now()) },
    view: k => k.s.now.length ? [
      h('ul', k.s.now.map(x => k.row(x.key, x.text, t('since', { ago: ago(x.since) })))),
      host.go && h('div', { class: 'acts' }, k.button(t('all'), () => { k.shut(); host.go('/alerts') }))
    ] : !k.strip && k.none(t('none'))
  })
}

export default host => alertsPlugin({
  // title 给旧版框架看，新版用 label，跟着语言变
  blocks: [
    { id: 'all', path: '/alerts', title: '告警', label: () => words(host)('page.title'), // i18n: 旧版框架只认 title
      component: createPage(host), fits: ['page', 'settings'], perm: 'alerts:read' },
    { id: 'now', title: '待处理告警', label: () => words(host)('now.title'), // i18n: 同上
      component: createNow(host), fits: ['home', 'side', 'notice', 'dialog'], at: ['home'], perm: 'alerts:read', order: 20 }
  ]
})
