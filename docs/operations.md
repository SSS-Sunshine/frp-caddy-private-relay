# 验证与回滚

## 分层验证

1. 公网主机能独立管理登录，DDNS实际AAAA地址正确；Fake-IP/TUN需分开排查。
   TCP连接建立不等于SSH握手成功。
2. 中转机`systemctl is-active frps caddy`；`ss -ltn`：
   17000公开、18022/18080/18081/18118等仅回环。
3. 内网普通用户`journalctl --user -u frpc -n 80 --no-pager`：
   login success、各代理start success。
4. 内网管理员`journalctl -u sshd-edge-tunnel -n 80 --no-pager`；
   `stat /run/sshd`；`ss -ltn | grep 22022`。
5. 客户端用**私钥而非.pub文件**测试：
   ```bash
   ssh -6 -i ~/.ssh/id_ed25519 -p 12222 tunnel@relay.example.com
   ```
   实际部署时替换域名和用户名；不要用SSH关闭host key验证。
6. 检查HTTPS证书、登录、退出登录、WebSocket和API，确认未跳转回内网地址。
   不要用curl -k来宣称公网证书可信；本地自签名访问另行建立信任。
7. RustDesk使用域名:21118，测试真实认证/画面；不要把LAN发现端口一起暴露。
8. 断开旧终端前建立新的独立SSH会话，旧会话未断不代表新连接可用。

## 无需重启整机的目录修复验收

- 先备份服务文件和drop-in；确保另有可用控制台/管理通道。
- 启用新的RuntimeDirectory配置后重启专用SSHD并建立新连接。
- 如主SSH原本已经在运行，不擅自停止它来做试验；只在维护窗口和权限明确时
  执行主服务生命周期测试，并恢复测试前状态。
- 检查两服务的RuntimeDirectoryPreserve=yes和目录root:root:0755。
- “重启后自动创建”是systemd语义；不代表本轮实际重启整机验收过。

## 带宽

FRP本身没有此包设置的固定带宽上限；吞吐受两端带宽、转发方向、CPU、丢包和协议影响。
网页测速应用、虚拟机、物理宿主机是不同测试路径，不能互相替代。
用原生iperf3分别测正向、反向、单流、多流；不要为提高测速数字永久隐藏单流丢包问题。
不附带原始抓包和生产测速日志。

## 备份与回滚

- 安装前将原配置和systemctl cat输出保存到仓库以外的受保护备份目录。
- 本包不提供一键覆盖/一键删除生产配置。
- 回滚恢复备份的FRPC、FRPS、Caddy配置和对应单位，校验后reload/restart必要服务。
  重启FRP会中断该FRP承载的活动连接，不应承诺零中断。
- 运行目录修复回滚仅删除本次新增的drop-in；不要删除发行版ssh.service。
  删除后daemon-reload会重新暴露原来的目录生命周期问题。
- 两个socket代理的.service无需enable，启用对应.socket自动激活。
- 公网地址变化时使用域名重连，保留本地控制台；不要把当前IPv6写死提交。
