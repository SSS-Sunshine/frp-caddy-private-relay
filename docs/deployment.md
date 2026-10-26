# 部署步骤（人工审阅后执行）

本仓库不自动改生产主机。不要把示例原封不动覆盖已有SSH、Caddy或FRP配置。
先备份、确认可用的控制台/第二管理通道，逐项安装并验证。默认端口必须先查冲突。

## 1. 依赖和预检

- Linux/systemd；本部署基线为Ubuntu24。FRP客户端与服务端都基于0.71.0。
- 从 [FRP官方发布页](https://github.com/fatedier/frp/releases/tag/v0.71.0) 获取匹配架构文件并核对校验值。
- Caddy需要 [AliDNS模块](https://github.com/caddy-dns/alidns)；
  先运行 `caddy list-modules` 确认包含 `dns.providers.alidns`。
  模板采用已有部署语法，不提供自动编译或未经核验的升级脚本。
- OpenSSL、Python3.11+。若使用PHP测速站等额外服务，另行部署，不属于本包。
- `ss -ltnp` 检查端口；`systemctl cat ssh.service` 检查发行版SSH单位。
- 确认DNS域名的实际AAAA记录、两端IPv6出站/入站可达和系统时间正确。
- 示例发布的IPv6socket可能同时接受IPv4，受系统bindv6only影响；
  精确控制访问范围应使用主机防火墙，而非假设socket只接受IPv6。

## 2. 准备本地参数（不可提交）

```bash
mkdir -p .local
chmod 700 .local
cp config.example.json .local/config.json
chmod 600 .local/config.json
# 编辑 .local/config.json，替换全部示例值。
# 面板密码可用 openssl rand -hex 24；Caddy哈希用 caddy hash-password 交互生成。
python3 scripts/render.py --config .local/config.json
bash scripts/generate-pki.sh your-real-relay-domain
```

渲染器拒绝示例域名、弱面板密码、非法用户名或非bcrypt哈希。
配置中的Token采用文件来源；生成器产生两端共享Token而不是将Token写入TOML。
`.local/`和`dist/`均被忽略。Windows下仍需自己确认本地ACL；
POSIX的0600并不等价于Windows ACL。

## 3. 公网中转机

1. 创建系统用户 `frp` 和 `caddy`（已有则不重复创建），安装已校验的FRPS至
   `/usr/local/bin/frps`，含AliDNS模块的Caddy至`/usr/local/bin/caddy`。
2. 创建 `/etc/frp/pki`（root:frp 0750），放入**新生成**的server.crt、
   server.key、ca.crt；其中文件root:frp 0640。
   将相同的新Token放到`/etc/frp/token`（root:frp 0640）。
   不要将ca.key或客户端私钥放到中转机。
3. 安装`dist/frps.toml`为`/etc/frp/frps.toml`（root:frp 0640）。
   配置本身含面板密码，不可重新提交。
4. 创建`/etc/caddy`，安装`dist/Caddyfile`。
   从`templates/alidns.env.example`人工创建`/etc/caddy/alidns.env`
   （root:root 0600），配置仅限目标DNS区域的AliDNS密钥。
   为caddy用户创建可写的`/var/lib/caddy`（及其.local目录）。
5. 复制`systemd/relay/`下frps.service、caddy.service，以及两组
   `edge-ssh-tunnel.*`、`edge-rustdesk-tunnel.*`到`/etc/systemd/system/`。
   已有生产Caddy服务时先合并所需配置，不要盲目替换它。
6. 校验：
   ```bash
   sudo /usr/local/bin/frps verify -c /etc/frp/frps.toml
   sudo /usr/local/bin/caddy adapt --adapter caddyfile --config /etc/caddy/Caddyfile >/dev/null
   sudo systemd-analyze verify /etc/systemd/system/frps.service /etc/systemd/system/caddy.service
   ```
   `caddy validate`还需加载AliDNS环境并具备读取本机文件的权限；
   校验不等于公网证书签发成功。
7. 人工确认依赖、认证、防火墙和回滚路径后启用FRPS、Caddy和两个socket：
   ```bash
   sudo systemctl daemon-reload
   sudo systemctl enable --now frps.service caddy.service
   sudo systemctl enable --now edge-ssh-tunnel.socket edge-rustdesk-tunnel.socket
   ```
8. 防火墙只开放确实使用的入口：17000/TCP、12222/TCP、21118/TCP和选用的HTTPS端口。
   不开放7500、2019及180xx/18xxx落地端口。可限制管理入口的来源地址。
   不使用的应用代理应从FRPC、FRPS allowPorts、Caddy和防火墙同步移除。
9. DNS-01自动续证由Caddy管理；保持DNS凭据有效和Caddy存储持久。
   可选安装只读证书检查脚本/定时器，创建root:root 0600的
   `/etc/caddy/cert-check.env`并设置`CERT_DOMAIN=你的域名`。
   脚本目标路径为`/usr/local/sbin/check-certificate`，权限0755。
   该检查只报错，不会自动重启Caddy；需自行接入故障通知。

## 4. 内网机

1. 用真实普通Linux用户替代示例tunnel。创建其`~/frp`（0700），
   安装FRPC可执行文件及`dist/frpc.toml`。
2. 复制**新生成**的client.crt、client.key、ca.crt和与中转机一致的Token到
   `~/frp/`；所有者为该用户，文件0600，frpc二进制0755。
   不复制CA私钥或服务端私钥。
3. 复制渲染的`frpc.service`到该用户的`~/.config/systemd/user/`。
   校验 `~/frp/frpc verify -c ~/frp/frpc.toml`。
   持续开机运行需管理员执行`loginctl enable-linger 用户名`；
   再由该用户执行`systemctl --user daemon-reload`和
   `systemctl --user enable --now frpc`。此用户级服务的加固项也需检查journal；
   不同systemd/user namespace策略可能影响可用性。
4. 保留该机自己的`/etc/ssh/ssh_host_*`，不要从别的主机复制host key。
   安装渲染的`sshd_config_edge_tunnel`到`/etc/ssh/`。
   将允许的**公钥**由管理员审阅后放入该用户`~/.ssh/authorized_keys_tunnel`；
   目录0700、文件0600且归该用户所有。私钥始终保留在各自客户端。
5. 安装`sshd-edge-tunnel.service`及
   `ssh.service.d/90-preserve-runtime-for-tunnel.conf`。
   专用服务自行创建`/run/sshd`；为首次sshd配置测试可执行
   `sudo install -d -o root -g root -m 0755 /run/sshd`。
6. `sudo sshd -t -f /etc/ssh/sshd_config_edge_tunnel`；
   `sudo systemd-analyze verify sshd-edge-tunnel.service`；
   确认后daemon-reload并enable --now专用服务。
   不改变主SSH的密码策略、不关闭主SSH、不重启整机来验证。
7. 检查应用认证。FRP认证不是网页登录、RustDesk永久密码或API认证的替代品。
   原应用需要处理真实Host、Forwarded头和相对URL，避免登录跳转回不可达的内网地址。

## 5. DDNS

DDNS-go等工具可独立维护域名AAAA记录。必须使用域名而不是把动态IPv6写死。
供应商凭据、DDNS配置文件和Webhook完全不入库。
地址变化时现有会话会断开；新连接恢复时间取决于DDNS周期、DNS缓存和FRPC重连，
不能保证无感切换。
