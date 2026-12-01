# Skill 精简接口契约

API 基础路径由 `QINGHUI_API_BASE_URL` 配置，默认以 `/api/v1` 结尾。

本包生产默认值：`QINGHUI_API_BASE_URL=https://qhuiai.com/api/v1`、`QINGHUI_WEB_BASE_URL=https://qhuiai.com`；公共客户端 ID 仍为 `qinghui-workbuddy-skill`，不因平台商品名改变。旧域名 `www.qinghuiart.com` 会重定向，不能替代当前 API 基础地址。测试环境 Token 不可沿用到生产环境，必须重新授权；服务端签名密钥不在本包配置。发布时排除 `.env` 和 `.venv`，不要转发个人凭证或其他电脑的虚拟环境。

## 通用接入与兼容命名

本接口承载清绘 Agent Skill 的授权、会话、附件和任务能力，最初从 SeaWork 接入演进。`/workbuddy`、`workbuddyConversationId`、`WB_` 错误码及 `HB_WORKBUDDY_*` 配置均保留为兼容协议标识，不代表新平台已完成适配。本目录仍是 SeaWork 平台 Skill，不直接视为 Codex/ChatGPT 安装包。

后续平台适配复用现有接口和五张表，不另建平台专用生成链路。当前公共 `client_id` 仍须与服务端配置一致，不能自行改名；各平台独立保存凭证与本地状态。新平台的 `threadId` 使用稳定的 `<platform>:<宿主会话ID>`（总长不超过 191 字符），已有 SeaWork 标识不变。此前缀只用于避免会话混用，不用于认证平台身份；具体宿主标识来源和运行能力在对应平台适配时验证。

Skill 打开网页使用 `QINGHUI_WEB_BASE_URL`；后端生成设备授权页及旧协议页地址使用独立的 `HB_WORKBUDDY_WEB_BASE_URL`。两者应指向同一环境的清绘 Web 根地址，不带 `/home`；不复用原有邀新配置 `HB_USER_INVITE_BASE_URL`。

## 授权（1.0.13 设备码）

- `POST SeaWork/oauth/device/code`：JSON `{clientId}`。返回私有 deviceCode、可展示 userCode、verificationUri、verificationUriComplete、expiresIn、interval；默认 600 秒/5 秒，以响应为准。
- 网页 `/workbuddy/device?user_code=...` 使用现有 Web 登录态调用 `POST SeaWork/oauth/device/inspect`（JSON `{userCode}`）与 `POST SeaWork/oauth/device/confirm`（JSON `{userCode, approved: true/false}`）。不取得 Skill Token，不返回 localhost。approved 无默认值。
- `POST SeaWork/oauth/token`：JSON `{grantType: "urn:ietf:params:oauth:grant-type:device_code", clientId, deviceCode}`。脚本读取私有码，不通过聊天或命令行传入。成功返回现有 accessToken/refreshToken/tokenType/accessExpiresIn/refreshExpiresIn，仅由 Credentials 保存。
- 待确认 HTTP 400，data.errorCode=WB_DEVICE_PENDING、data.error=authorization_pending；过快 WB_DEVICE_SLOW_DOWN/slow_down 附 interval，每次过快增加 5 秒。拒绝/取消/过期终止，网络与 429/5xx 保留原请求。统一响应仍为 success/message/data。
- `POST SeaWork/oauth/device/cancel`：JSON `{clientId, deviceCode}`。不撤销已有登录；issuing 返回 409/WB_DEVICE_BUSY，consumed 返回终态，先领取再决定退出。
- 领取固定同一条授权记录，响应丢失在有效期内可恢复；授权已刷新或撤销后不重复签发。Redis 临时状态、旧正式授权表复用，无新增 SQL。
- 后端保留旧 authorization_code+PKCE、新旧 Refresh Token 轮换和 `POST SeaWork/oauth/revoke`。`GET SeaWork/me` 验证已有授权；Access 默认两小时，Refresh 默认三十天，每次刷新轮换。新版客户端不再选择浏览器或使用 localhost 回调。
- 404/405 表示配套服务尚未部署，明确停止，不静默降级。已登录旧包仍可使用原接口，不把新 Skill 当作服务已上线。

### 新用户运营邀新来源

`QINGHUI_INVITE_CODE` 生产默认 rJVKemXE，优先级仍为进程环境变量、私有文件、默认值，显式空值不携带。脚本只在 verificationUriComplete 后追加 invite_ucode，不修改 user_code；网页先暂存来源，再复用短信登录/扫码绑定手机号，首次注册按原渠道归因，老用户不改来源。该码不作为可信平台身份或权限凭据，不加入确认、Token、生成请求。前端未接入发布前不能声称来源已生效。

## 会话与画板

- `GET SeaWork/threads/{threadId}/conversations`
- `POST SeaWork/threads/{threadId}/conversations`
- `PUT SeaWork/threads/{threadId}/active-conversation`
- `PATCH SeaWork/conversations/{mappingId}`
- 复用 `POST insert/hb/project` 创建专属画板。
- 复用 `POST get/hb/project/detail` 验证画板仍存在。

## 上传与生成

1.0.16 的 CLI 生成分支内部先复用既有 GET SeaWork/me 与 Refresh Token 刷新逻辑，授权可用后在同一进程生成；没有可用授权时返回 login_required，不创建生成任务、上传附件或自动申请设备码。独立 --auth-status 保留为检查命令，后端接口与生成入参均不变。

- `GET SeaWork/capabilities`：每个模型的 `defaults` 与后端生成补值共用同一来源；参数含义与 `/chat/stream/new` 相同，缺省字段不代表固定默认值。

- `POST SeaWork/uploads`：multipart 字段 `file`。
- 1.0.17 由宿主按用户本次意图选择历史成品及本轮参考，每份文件重复传入 `--attachment`，复用此上传接口；已有已登记附件字段及顺序继续沿用，不新增接口、角色字段或 SQL。图号与素材用途仅在提示词中作最小来源绑定，详见 `capability-guide.md`。历史与本轮图片混用时须显式传入两类素材，不能依赖后端补图。
- `POST chat/stream/new/sse`：必须包含唯一 `clientRequestId`、`workbuddyConversationId`、`hbProjectId`。

生成使用文案与资源双步 SSE。第一段 `completed` 仅含说明文案，不代表整笔成功；最终 `result` 为受控任务结果，`error` 为失败，`done` 仅表示流结束。Agent 幂等重放可返回 JSON/HTTP 202；202 表示原任务仍在处理，转入任务轮询，不能再次提交新任务。

## 任务

- `GET SeaWork/tasks/{taskId}`
- `GET SeaWork/tasks/{taskId}/result`
- `GET SeaWork/tasks/{taskId}/download`：媒体任务的受控 ZIP 下载，必须携带 Access Token。
- `POST SeaWork/tasks/{taskId}/cancel`

状态：`accepted`、`generating`、`succeeded`、`failed`、`cancel_requested`、`canceled`。

任务查询/结果新增 `generationParameters`（最终采用的 type/model/question/size/time 等，不含附件签名）、`startedAt`、`finishedAt`。完成任务的 `timings.backendSeconds` 由任务开始/结束时间计算，包含后端处理，不等同纯模型推理耗时。旧任务无快照时返回空参数，不猜测补值。

下载响应新增 `Server-Timing`：`manifest` 为归属/清单校验，`prepare` 为会员水印/导出转码准备，`pack` 为服务端拉取媒体与打包，单位毫秒。Skill 转为 `serverManifestSeconds/serverPrepareSeconds/serverPackSeconds`；`downloadSeconds` 包含服务端准备与网络传输，不能重复累加。`extractSeconds` 是本地解包，`localTotalSeconds` 保持原生成/恢复内部流程口径（恢复调用不是原任务总耗时），不含 bootstrap。1.0.16 的 `authCheckSeconds` 是本次生成前内部授权检查/刷新的独立耗时，不包含于 localTotalSeconds；两者不能与其内部 backendSeconds 等嵌套阶段重复相加。所有计时均不包含 SeaWork 模型后续思考与回复时间。

Skill `files` 直接返回解包后的媒体，`archives` 保留 ZIP。交付不执行本地成品宽高、比例、分辨率或时长检测，不返回 `media`、`inspectSeconds` 或缺少探测工具的提示。`verification` 仅比较显式请求与后端 `generationParameters`：`checkedFields` 是实际比对的参数字段数，状态为 `checked`、`mismatch` 或无可比参数时的 `not_available`。只有 `WB_REQUEST_PARAMETER_MISMATCH` 需要说明具体差异，不自动再生成；不向用户补报本地核验状态，不把请求或后端参数说成成品实测值。

图片、视频、音频的 result 返回受控 `downloadPath`，视频可另含受控 `last_frame_url`，不返回原始存储 URL。文本 result 使用 `{mediaType: "text", text, model}` 返回完整 Markdown，不返回余额、套餐或上游账号等内部账单字段。图片/视频不再由 Skill 引导首次水印确认；若旧服务仍返回 `WB_WATERMARK_AGREEMENT_REQUIRED`，CLI 返回明确的未完成下载错误和 `backendUpdateRequired=true`，不输出网页确认操作。取消服务端旧拦截、自动水印规则和账号素材开关的实际执行属于后端配套项，不能把本包更新当作后端已上线。

## 2026-11-03 自动水印与账号素材设置

本生产包已同步自动水印与账号素材设置契约；相关逻辑由后端执行，须确认配套服务已部署后再做真实联调，不能把本地包更新等同线上已生效。

- SeaWork 图片/视频下载不再受 `resource_loaded` 二次水印确认阻断，不写入已确认状态，也不改用户的 Web 去水印选择。
- 下载时按当前绑定 Key 的有效套餐决定会员身份：会员默认无水印，非会员有水印；复用既有图片叠水印、视频导出和 ZIP 归属校验。
- 套餐查询失败返回 `WB_MEMBERSHIP_UNAVAILABLE`，不把失败当作非会员；恢复原 taskId 下载，不创建第二笔付费生成。
- 视频按当前授权账号 `agree_video_model_protocol` 决定 `auto_check_material`，新用户默认 0/关闭，已开启账号仍开启，不弹确认、不修改用户设置。该字段由服务端读取后写入第三方 Agent 上游请求，Skill 不自行补写。
- 普通 Web 下载仍按原有会员加 `remove_watermark` 规则，素材参数亦不受第三方分支影响；Web 旧水印页面及确认接口保留兼容，不要求前端新增页面。

### 下载状态响应头

| 响应头 | 含义 |
| --- | --- |
| `X-Qinghui-Media-Type` | 本次成品类型：image/video/audio |
| `X-Qinghui-Has-Active-Package` | 图片/视频当前套餐身份，1 会员 / 0 非会员；音频不查询、不返回 |
| `X-Qinghui-Watermark-Applied` | 本次导出实际水印结果，1 有 / 0 无；音频为 0 |
| `Server-Timing` | 沿用已有 manifest/prepare/pack 毫秒计时 |

Skill 将完整、有效的响应头转换为 `deliveryPolicy`。仅非会员且实际携带水印时附 `notices`，图片原文为“当前为非会员，生成图片将携带水印，开通清绘会员即可一键去水印。”视频替换为“生成视频”。缺少或非法的状态字段不被当作 false，不额外查询账号详情，不假设身份。

### 发布和验收清单

1. 生产环境验收前，确认已部署与本包 1.0.19 配套的后端和设备授权网页，再安装本生产 Skill。本次只更新本地生产交付包，不部署服务；原数据库默认值保留，无须为本包补跑 SQL。
2. 会员/非会员首次下载均不再跳水印确认页；会员无水印，非会员有水印且有固定提示。
3. 会员曾手动开启 Web 水印时，Agent 仍按新规则无水印，Web 原规则保持；换 Key、套餐到期或开通后以本次下载状态为准。
4. 新账号素材开关为 0，已有账号开为 1、关为 0，均按保存值透传，不改原提示词、模型、尺寸与时长。
5. 音频、文本不出现图片水印提示；老后端无状态头时不编造会员身份；会员查询失败、下载失败只恢复原任务。
6. 保留跨账号/被删除资源限制、计费幂等、取消和 Web 原有行为。授权仍须本人在浏览器中完成。


## 1.0.15 视频尾帧契约（需配套后端发布）

上游资源步顶层有 `last_frame_url` 时，旧 JSON 和 SSE 两个 Agent 入口会将其归档到现有 images，并随任务 result_json 保存尾帧引用。无须新增表或 SQL；尾帧不成为新成品历史、不替换主视频 fileId、不重复投放画布。未提供尾帧的模型和旧任务保持原有结果。

成功任务的 `data.result` 示例：

```json
{"mediaType":"video","downloadPath":"SeaWork/tasks/<taskId>/download","last_frame_url":"SeaWork/tasks/<taskId>/download?artifact=last_frame"}
```

- `GET SeaWork/tasks/{taskId}/download` 的 `artifact` 缺省为 `primary`，返回原 ZIP，行为不变。
- `artifact=last_frame` 返回 `image/png` 二进制，必须本人有效 Access Token、成功的视频任务、本人尚有效的主成品历史及服务端尾帧归档引用。客户端不能传 fileId 或外部 URL。继承图片会员水印策略，套餐判断失败明确返回错误；Web 原下载不变。
- 受控 `last_frame_url` 是 API 基础地址下的相对路径，不是可公开访问的存储链接；它既不是生成请求参数，也不代表下次请求会自动引用此图。
- 资源不存在返回 404 / `WB_LAST_FRAME_UNAVAILABLE`，导出临时失败返回 503 / 同一错误码。上游图归档失败时只在成功视频结果附 `lastFrameError=WB_LAST_FRAME_UNAVAILABLE`，不把视频任务改成失败。归档只接受公网直达 http(s) 图片，拒绝内网、重定向和超过图片归档限制的响应；不抽帧、不再次请求生成。
- CLI `files`/`archives` 仍是主视频；另有 `lastFrameFile`（本地 PNG）、`lastFrameDeliveryPolicy` 和 `timings.lastFrameDownloadSeconds`。尾帧下载失败时返回 `lastFrameError` 对象，主视频照常交付，`--resume <原taskId>` 可恢复已有归档图下载；归档本身失败时无法通过重复下载补造尾帧。
- 首次 SSE、旧 JSON、幂等重放和 `GET .../result` 返回相同受控尾帧引用。部署前先更新后端再测试此包；旧后端不返回字段时不触发额外尾帧请求。上游模型是否返回尾帧、真实导出与会员水印仍需环境联调。


## 1.0.18 统一业务扩展与资源清单（需配套后端发布）

目的：后续普通公开数据加到 `metadata`，视频片段、封面、音频等加到 `artifacts`；SeaWork 无需按每个新业务字段增加映射。只作用于第三方 Agent 分支，普通 Web、原主成品选择、计费、上下文与生成规则不变。

上游资源步最终 JSON 在原 `type/order/url` 等字段同级提供：

```json
{
  "type": 2,
  "order": "2",
  "url": "https://storage.example/main.mp4",
  "metadata": {"newBusinessField": {"value": 1}, "clipCount": 2},
  "artifacts": [
    {"role": "clip", "mediaType": "video", "url": "https://storage.example/clip1.mp4"},
    {"role": "clip", "mediaType": "video", "url": "https://storage.example/clip2.mp4"}
  ]
}
```

- 上例 URL 为格式占位。原主成品照旧由 `url` 交付，清单只列额外资源，不能把同一个主文件重复列入。未知顶层 `t...url` 不自动识别、不递归扫描 URL；上游负责人将其数组映射成上述清单一次，之后增加同类片段不再改 SeaWork。
- `metadata` 必须是公开 JSON 对象，最多 32 KiB、嵌套不超过 8 层，支持数组。上游不得放凭证、账号/余额/账单、内部文件 ID、源站或签名地址；后端另过滤相关键和 URL 值，不能把过滤器当作任意内部响应的公开许可。资源放 artifacts。无效对象只报 `metadataError=WB_RESULT_METADATA_INVALID`，不影响主任务成功。
- `artifacts` 最多 20 个附属项，顺序保留；每项 `mediaType` 必填 image/video/audio，`url` 必填公网直达 http(s) 地址；`role` 可省略为 attachment，规则为小写字母开头、随后小写字母/数字/下划线/短横线，总长最多 32，不能使用 primary。上游无需提供 id/fileId，服务端不会信任其引用。
- 资源只归档到既有 images 和任务 result_json，不新增成品历史、画布投放或生成。请求前校验实际 DNS 公网地址，拒绝重定向、类型不符和超过既有媒体大小上限。图片仍走格式校验；失败项独立返回 `artifactErrors`，其他项按序交付。归档失败未保存文件时，恢复下载不能补造资源。
- 当前文本结果只支持 metadata，没有主媒体历史的文本任务不能挂附属媒体；返回 manifest 错误，不旁路下载。图片、视频、音频可携带不同媒体类型的附属资源。

成功媒体任务的 `data.result` 保留旧 downloadPath/last_frame_url，再增加：

```json
{
  "mediaType": "video",
  "downloadPath": "SeaWork/tasks/<taskId>/download",
  "metadata": {"clipCount": 2},
  "artifacts": [
    {"id": "primary", "role": "primary", "mediaType": "video", "downloadPath": "SeaWork/tasks/<taskId>/download"},
    {"id": "resource_1", "role": "clip", "mediaType": "video", "downloadPath": "SeaWork/tasks/<taskId>/download?artifact=resource_1"},
    {"id": "resource_2", "role": "clip", "mediaType": "video", "downloadPath": "SeaWork/tasks/<taskId>/download?artifact=resource_2"}
  ]
}
```

- id 为服务端按上游位置生成的 `resource_N`，失败项可能留号；primary 固定为原主成品，旧视频尾帧有归档时为 last_frame，仍支持原 last_frame_url。公开清单无内部 fileId 或源站 URL。
- `GET SeaWork/tasks/{taskId}/download?artifact=resource_N` 返回该资源的 ZIP，需本人成功任务、未删除的本人主成品历史、该任务内的归档项。按每项真实媒体类型复用会员策略/图片视频导出器，音频不加水印；会员查询失败明确报错，客户端不能传任意 fileId/URL。未知资源 404，导出失败 503，均为 WB_RESULT_ARTIFACT_UNAVAILABLE。
- CLI `artifacts` 含每项 id/role/mediaType/files，ZIP 项另含 archives；下载有可信状态时附 deliveryPolicy。primary/旧尾帧只下载一次；顶层主 files/archives、lastFrameFile 等保留。metadata 原样保留公开对象，附属失败不推翻主 completed，不重复扣费。
- 首次 JSON、SSE、幂等重放和 result 恢复共用同一出口；恢复只使用原 taskId。更新后端后安装本包测试，旧后端无清单继续原交付；旧任务不会凭空补齐本次新增资源。无 SQL，无前端改动，未部署、未做真实积分验收。
