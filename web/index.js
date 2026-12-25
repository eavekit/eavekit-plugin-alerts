// 告警的前端：只有逻辑，页面由站点写。界面上的几块由站点传进来
import { definePlugin } from 'eavekit-web'

export const alertsPlugin = ({ blocks = [] } = {}) => definePlugin({ name: 'alerts', protocol: '0.1', blocks })

// host.api 见协议第 10 节。每一条是 { key, text, since, quiet }，时间是毫秒，quiet 是到什么时候之前不提醒
export const createAlerts = host => ({
  list: async () => (await host.api.get('/alerts')).items,
  past: async () => (await host.api.get('/alerts/past')).items,
  quiet: (key, hours) => host.api.post('/alerts/quiet', { key, hours })
})
