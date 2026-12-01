# 首次启动与统一设备码授权

本说明适用生产包 1.0.19。生成命令内部检查/刷新已有授权，可用时直接生成；设备码有界监控继续保留，领取完成后由当前模型任务继续原请求。生成、提示词、费用、会话、SSE、受控下载与任务恢复继续以 SKILL.md 为准。

## 环境与固定入口

使用宿主已有 Python 调用 `scripts/bootstrap.py`，或宿主已提供 sh/Bash 时使用 `sh scripts/run.sh`。不让用户选择操作系统，不打开可见终端，不在固定入口前另写安装程序。

以下为命令索引，不是需要逐条执行的启动步骤。正常生成直接调用生成命令，固定入口自动准备环境，无需先执行 --init 或 --auth-status。

```text
<启动入口> --type image --prompt "<本次用户原文>" --thread-id "<宿主会话ID>" --work-dir "<当前工作区绝对路径>"
<启动入口> --init
<启动入口> --auth-status
<启动入口> --login
<启动入口> --login-wait --login-request-id <login返回的requestId>
<启动入口> --login-wait --login-request-id <同一requestId> --login-wait-seconds 30
<启动入口> --login-status
<启动入口> --login-open
<启动入口> --login-cancel
<启动入口> --login --login-retry
<启动入口> --logout
```

- 最低 Python 3.11。已有 3.11+ 创建或复用私有 `.venv`；已有合格 3.13 不降级。只在缺少可用解释器时准备运行时，不因为当前为 3.11 强制下载 3.13。
- 锁定依赖不升级。先尝试清华、阿里、华为既有镜像；解释器下载与 PyPI 依赖安装分阶段处理。原无窗口执行方式保留。
- `--init` 不登录、不生成，仅用于用户明确要求的环境检查；正常生成无需预先单独执行。stderr 的 environment_ready 只表示运行环境就绪。
- 申请/单次查询/重显/取消为短命令，login-wait 是默认最多 600 秒的监控命令，无本机监听、浏览器探测或回调进程；`--browser`、`--browsers` 不再提供。监控与生成长任务均由宿主保持生命周期。

## 授权与恢复

1. 用户要求生成时直接执行原生成命令：内部复用 authorization_status 查询/刷新已有身份，可用后在同一进程继续；只有返回 login_required 且未提交任务才进入设备授权。网络失败不转为重新登录。独立 --auth-status 保留给主动查询或排障，不作为每次生成的额外前置命令。
2. `--login` 返回链接、userCode、requestId、action.waitCommand 及有效期/间隔。先在用户可见的进度消息里展示链接和短码，由本人网页登录确认；不要以最终回复结束任务，也不要求用户再发“完成了”。网页仍不负责自动唤醒 App。
3. 展示后立即运行 action.waitCommand，用宿主真实提供的后台任务工具跟进至最终 JSON；没有后台工具时保持长命令，宿主窗口较短时使用 30 秒分段监控。监控内部复用 login-status 的 nextPollAt，正常等待不频繁发 HTTP，slow_down 按新间隔查询；拒绝、取消和过期停止。
4. 网络、HTTP 429/5xx 暂时失败保留原设备请求；下一次查询仍用原请求，不重新申请。HTTP 404/405 提示配套后端未支持，不改为本机回调。
5. 成功先保存私有凭证，再返回 authorized。保存失败保留原设备码，服务端在有效期内允许同一未刷新授权重领；不因响应丢失创建另一条授权记录。已刷新/撤销后旧码不再可重领。
6. `--login-open` 只展示原链接，`--login-cancel` 真正结束服务端等待。已进入签发时服务端返回 busy；已签发时先领取再由明确的退出请求撤销，不假报已取消或已退出。
7. 失败终态只有用户明确要求才能用 `--login --login-retry` 重新申请。重复普通 login 只返回原状态。
8. `--logout` 与结束等待不同，继续调用原 revoke 撤销当前 Skill 授权。

## 模型不得提前结束当前任务

- 先以可见的中间消息展示授权链接，再启动监控；不要把唯一链接只写到工具日志里。
- 能使用宿主原生后台执行时，必须拿到真实任务 ID 并持续读取结果。Bash/TaskOutput 只是当前官方 CLI 的工具实例，实际 SeaWork 端以真实工具列表和 schema 为准，不编造工具或字段。
- 使用 TaskOutput 时单次等待建议不超过 60 秒，返回 running 继续等同一任务；不要因为拿到后台 ID 就结束对话，也不要一边运行旧监控一边启动新监控。
- 没有后台工具时保持宿主长命令；必要时用 --login-wait-seconds 30 分段。awaiting_authorization + waitTimedOut=true 只表示分段结束，应在原有效期内监控原 requestId。
- 只有最终 status=authorized 才说明凭证已私有保存；不以命令任务 completed、网页 approved、用户口头确认或 stderr 日志代替。
- 之后按原请求继续：只登录/查能力不额外生成，原本要求生成则无需用户再回话，直接执行原生成命令，不额外重复 --auth-status；已有 taskId 则恢复该任务。继续前处理用户期间的取消、更改或撤回指令。
- 禁止用“等你授权好后告诉我，我再继续”作为正常等待流程。超时过期、拒绝、取消、不可恢复错误或宿主实际终止才结束，并准确说明原因。
- nohup、&、独立进程 PID 不能自行唤醒已经结束的模型；当前模型任务需持续等待宿主结果。不得把官方 CLI 有后台工具写成手机/网页云端已验收。

官方参考：后台命令、TaskOutput 与工具行为。文档仅说明该 CLI 的工具能力，不替代各 SeaWork 执行端实测。

## 监控实现与边界

- --login-wait-seconds 为 1～600 秒，默认 600。到期只结束本次监控窗口，不取消原设备授权、不续期；正在执行的单次 HTTP 查询仍受既有短超时约束。
- requestId 为原 deviceCode 对应的非凭证摘要，领取和清理私有码后继续保留，用于固定同一次授权。模型可使用 action.waitCommand，不能读取私有 deviceCode。--login-request-id 仅与 --login-wait 同用。
- 同一私有目录只允许一个监控，领取/取消仍使用原短操作锁，等待期间不持有该锁。用户取消后监控会读取到 canceled；请求被替换则报 WB_AUTH_REQUEST_CHANGED，不能把新请求凭证用于旧任务。
- 正常每秒最多检查本地状态；实际 Token HTTP 请求由原 nextPollAt 控制，不是每秒轮询服务端。
- 监控只校验/领取和保存凭证，不请求生成、上传、下载或其他业务 API。用户原请求保留在宿主任务上下文中，不另写一份后台付费任务队列。

## 状态

| CLI status | 意义与下一步 |
| --- | --- |
| login_required | 当前没有可用凭证，可开始设备授权 |
| awaiting_authorization | 链接仍有效；按 retryAfterSeconds/interval 查询，不重复申请 |
| awaiting_authorization + waitTimedOut=true | 本监控窗口结束，接续同一 requestId；不是完成授权或用户任务 |
| authorized | 凭证已保存或原有授权可用，继续用户原请求 |
| denied / canceled / expired | 原请求终止，需用户明确重试 |
| failed | 展示稳定错误，不自动切换其他授权方式 |

服务端 pending、approved、issuing、consumed、denied、canceled 是设备请求状态。approved 仅表示网页已同意；只有 Skill 保存凭证并返回 authorized 才算 CLI 登录完成。

## 私有状态、来源与环境

- `.env` 保存凭证；`.auth/device.json` 保存私有设备码及等待状态，绑定 API/Web/client_id 指纹。模型不直接读取或改写这些文件，不把它们放进聊天、SQLite、附件、资料库或 ZIP。
- 新流程不使用旧回调的 `.auth/current.json` 或浏览器偏好；升级后继续复用合法旧凭证，不主动删除用户数据。
- user_code 是本次授权短码，invite_ucode 是公开运营来源短码。链接可以携带两者，含义不同；邀请码只用于首次注册，不进入 Token 交换。
- 新版所有入口采用同一设备码方式，无需判断手机/网页/桌面。云端任务间凭证持久化尚待实际验证，不承诺一次授权覆盖全部云端任务。
- 后端和前端发布后再联调，复制脚本成功不等于 SkillHub 安装成功。本生产包不自动覆盖测试包或 Codex 包；本地交付文件更新不等同 SkillHub 或已安装副本已更新。

## 诊断与联合测试准备

诊断事件只写 stderr，stdout 继续输出一个业务 JSON；stderr 有阶段信息不表示命令失败，以最终 status 和退出码为准。不要逐条把安装或授权内部事件作为用户任务回复。

- 环境阶段：environment_creating、dependencies_installing、environment_ready、environment_failed。
- 1.0.16 生成内部检查完成后输出 stage=authorization_checked，只有 status 与 seconds，不含凭证；最终 timings.authCheckSeconds 单列该检查耗时。原 localTotalSeconds 仍为生成/恢复内部流程时间，不含授权检查、bootstrap、宿主调度或用户等待，两项不可当作后端纯生成耗时。
- 授权阶段统一为 stage=device_authorization；主要事件为 request_started、wait_started、wait_finished、credentials_saved、request_finished、poll_retryable_error、credential_save_failed。wait_finished 表示监控进程结束，仍须看最终 JSON status，不一定授权成功。
- requestId 是与后端授权记录 ID 对应的非凭证摘要，可关联服务端日志，不是 deviceCode 或 Token。正常等待不重复输出事件。
- 日志不包含 Token、私有/用户短码、完整授权链接、配置字典和异常正文；网络或保存失败只记稳定错误码及必要异常类型。
- 本地替身联调无需真实 Token。完整授权须先发布配套后端与网页，由用户本人登录确认，脚本自动领取保存；不要要求用户在聊天提供 Web/Skill Token、短信验证码或服务端签名密钥。

## 验证状态

2026-11-04：新增设备码和 Python 3.11+ 适配。以本次交付记录的自动化结果为准；未由本包自动完成真实用户登录、云端完整授权生成、SkillHub 发布或跨任务存储验证。

2026-11-06：新增原请求有界监控、宿主持续等待与原意图接续。脚本本地验证与真实 SeaWork 不回话自动继续验收分开记录；本地脚本通过不等于各端已完成生命周期验收。

2026-11-10（1.0.16）：将授权检查与生成合并为一次 CLI 调用；保留首次设备码授权、原任务恢复和既有业务规则。本轮不改变后端、SQL、Web 前端、SSE 结果查询或下载逻辑。真实耗时收益由更新后的 SeaWork 暖启动对照确认。


2026-11-12（生产包 1.0.19）：在原生产包基础上同步测试包 1.0.19 的公共运行能力与规则，保留生产技能标识、API/Web 地址、充值入口及运营邀新短码。不随包携带凭证或运行状态，不修改后端、Web 前端或 SQL。本轮只做离线包检查和替身行为验证；未安装、部署或执行真实生产授权、付费生成、云端跨任务存储及 SkillHub 发布验收。生产须具备配套设备授权网页与后端，404/405 等服务缺失按原错误处理，不回退本机回调。
