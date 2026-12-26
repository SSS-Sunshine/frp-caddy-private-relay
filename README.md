# FRP + Caddy 私人反向隧道部署包

从实际部署整理的**脱敏配置模板**，不是生产配置备份，也不是 FRP 或 Caddy 的源码。
原生部署，不使用 Docker。基线：FRP **0.71.0** + Caddy **v2.11.4**（DNS-01）；不要理解为“最新版本”。

## 架构

```text
公网客户端 ──HTTPS / SSH / RustDesk──> 中转机
                                       │
                    Caddy / socket-proxyd
                                       │ 回环落地端口
                                     FRPS
                                       ▲ mTLS + Token
                                       │ 内网端主动出站连接
                                     FRPC ──> 内网应用
```

- 内网机（edge）：FRPC、仅密钥的独立 SSHD、已有应用。
- 公网机（relay）：FRPS、Caddy、systemd 端口代理。
- DDNS：在地址变化后更新域名；不包含供应商账号或 DDNS 配置。
- FRPS 落地端口只监听 `127.0.0.1`；只显式发布指定服务。
- HTTPS 使用 DNS-01，适用于 80/443 无法开放、网页使用高端口的场景。
- IPv6-only 中转机需要客户端和内网机具备 IPv6；域名不等于 IPv4 转 IPv6。

## 端口

| 公网入口 | 中转回环落地 | 内网应用 |
|---|---|---|
| 17000/TCP | FRPS 控制端 | FRPC 出站连接 |
| 18443/HTTPS | 18080 / 18081 | 3000 HTTP聊天页 / 443 HTTPS网关 |
| 18444/HTTPS | 7500 | FRPS认证面板 |
| 12222/TCP | 18022 | 22022 SSH |
| 21118/TCP | 18118 | 21118 RustDesk直接连接 |
| 8770/HTTPS | 18770 | 8770 HTTPS自定义应用 |
| 5212/HTTPS | 18712 | 5212 HTTP文件服务 |
| 8188/HTTPS | 18818 | 8188 HTTPS图形应用 |
| 6006/HTTPS | 18606 | 6006 HTTP训练日志 |

HTTPS后端与HTTP后端不能混用；这是基线部署的协议选择，不是所有应用的默认。
LibreSpeed是中转机上的独立服务，不属于隧道代码，未打包其源码/配置。

## 中转机可选运维扩展（非隧道模板）

同一台 IPv6-only 中转机在现网中已验证可并行承载以下本机运维服务（仅监听 `127.0.0.1` 并由同一份 Caddy DNS-01 证书提供高端口 HTTPS，**不纳入 `scripts/render.py` 核心隧道模板**）：

| 公网高端口 | 中转机本地上游 | 用途与要点 |
|---|---|---|
| `18446/HTTPS` | `127.0.0.1:9090` | **Cockpit 多机控制台**：启用 `AllowMultiHost = true` 与 `Origins = https://relay.example.com:18446`，以中转机为 Bastion 统一纳管内/外网节点 |
| `18447/HTTPS` | `127.0.0.1:3001` | **Uptime Kuma 监控面板**：集中监测站点可达性、TCP 端口存活与证书剩余有效期 |
| `22114/HTTPS` | `127.0.0.1:21114` | **自建 RustDesk OSS API**（配合 `22115–22119` 中继端口，与上表 `21118` 点对点隧道端口互不冲突） |

> 若部分内网应用（例如 Web UI 或文件服务）已停用，可仅保留实际启用的代理段，无需开放未使用的落地端口。

## 使用

1. 阅读 [部署步骤](docs/deployment.md) 和 [安全边界](docs/security.md)。
2. 在忽略的 `.local/config.json` 中填写你自己的域名、用户名、新的随机面板密码及Caddy密码哈希。
3. `python3 scripts/render.py --config .local/config.json` 只生成 `dist/`，不安装或重启任何服务。
4. 在安全环境生成全新的 FRP CA、两端证书和Token；绝不能复用别人的密钥。
5. 按部署说明分别安装并校验配置，保留可用的独立管理通道后再启用。
6. 按 [验证和回滚](docs/operations.md) 验收。

Python脚本要求Python 3.11+（Ubuntu24默认可满足）。Shell脚本要求Bash和OpenSSL。
实际安装的第三方二进制必须自行从官方发布页获取并校验；本仓库不附带二进制。

## 测试与脱敏

```bash
python3 -m unittest discover -s tests -v
python3 scripts/scan-export.py
bash -n scripts/generate-pki.sh scripts/check-certificate.sh
```

仓库使用独立、全新的Git历史；不上传生产运维目录历史。具体排除项见
[脱敏清单](docs/redaction.md)。本仓库即使设为Private，也不能作为密钥保险箱。

## 已包含的故障修复

独立SSHD声明自己的运行目录，主SSHD停止时保留共享目录，防止系统更新后
`/run/sshd`消失导致隧道握手失败。保持主SSH原有认证策略，不以关闭系统安全更新解决问题。

## 许可证

本仓库模板与脚本采用 [MIT License](LICENSE) 开源；实际部署所需的第三方二进制（FRP、Caddy 等）遵循其各自上游协议。
