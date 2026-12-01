# 错误处理

- `WB_AUTH_INTERNAL_COMMAND`：使用公开登录入口，不能直接运行 `scripts.auth`。
- `WB_AUTH_NOT_WAITING`：原链接已不可重开，先查状态；不能在取消或退出后继续使用旧链接。
- `WB_PROJECT_RECREATED`：重新执行原生成命令；Skill 会先重建当前会话画板。尚未创建服务端任务，不会重复扣费。
- `WB_UPLOAD_INVALID` / `WB_UPLOAD_FORBIDDEN`：检查附件格式、大小和当前账号归属，重新上传后使用新的 taskId。
- `WB_MODEL_UNAVAILABLE`：查询 capabilities，提示当前类型暂无可用模型。
- `WB_IDEMPOTENCY_CONFLICT`：本地错误地复用了 taskId；不得覆盖或修改原任务，生成新任务必须使用新 UUID。
- `WB_RESULT_NOT_READY`：继续查询原 taskId。
- `WB_MEMBERSHIP_UNAVAILABLE`：下载时会员状态查询失败，不代表非会员；保留原 taskId 和已成功的生成状态，稍后恢复下载，不重试生成、不提示用户已被判断为非会员。
- `WB_INVALID_PARAMETER`：显式尺寸/时长冲突、非正整数时长或扩展参数试图覆盖提示词等；未调用生成，按用户要求修正参数，不静默改成默认值。
- `WB_DOWNLOAD_FAILED` / `WB_RESULT_INVALID`：若附 `generationStatus=succeeded`，生成已完成；保存 `taskId`、已有 ZIP，使用 `--resume` 恢复，禁止重新生成。异常 ZIP 不执行其中的脚本或程序。
- `WB_REQUEST_PARAMETER_MISMATCH`：后端实际参数与本地显式请求不一致，必须说明差异；参数比对以显式请求为准，不能用后端返回值覆盖用户要求；该告警不代表检测了成品文件。
- `WB_TASK_ALREADY_TERMINAL`：展示既有终态，不自动再次生成。
- `WB_TASK_IN_PROGRESS`：同一 SeaWork 会话已有本地生成进程；等待原任务完成或按其 taskId 查询，不并发修改活跃会话。
- `WB_BALANCE_INSUFFICIENT`：必须完整回复“清绘平台余额不足，请立即充值。https://qhuiai.com/home?openType=recharge”，链接紧跟句子且可点击。以脚本 `errorMessage` 和 `action.url` 为准，不遗漏链接、不自动打开充值页、不重试付费生成。 链接文字必须为完整 URL，不替换成站点名称、“点击充值”或链接卡片。
- `WB_CANCEL_FAILED`：任务状态恢复为 generating，继续查询原任务，不伪造取消成功。
- 取消接口返回成功：表示远端任务已停止，不代表清风账单必然退款；不得根据清绘本地是否有成功账单行推断退款，应以清风实际账单为准。
- `WB_WATERMARK_AGREEMENT_REQUIRED`：按旧版服务下载拦截处理，返回 `backendUpdateRequired=true`，说明成品已生成但下载尚未完成；不提供 `agreementUrl`、不返回打开确认页的 `action`，也不调用协议确认接口伪造同意。等待维护人员更新服务后，只用原 `taskId` 执行 `--resume`；不自动反复恢复或重新生成。
## 设备码授权错误（1.0.16，兼容既有短命令）

- WB_AUTH_REQUIRED / WB_AUTH_EXPIRED / WB_AUTH_REVOKED：1.0.16 生成命令内部已验证/刷新凭证，返回 login_required 且未提交任务时按设备码流程由本人确认，不再额外插入 auth-status。任务已提交则保存原 taskId，授权恢复后查询原任务，不重新生成。
- login_required：当前生成尚未提交，继续原设备码授权与监控流程；它不是生成完成，也不表示已申请新的授权链接。独立 --auth-status 仅供主动查询或排障。
- WB_DEVICE_PENDING：尚未确认，按 interval 查询原请求。
- WB_DEVICE_SLOW_DOWN：按新 interval 减速，不重新申请。
- WB_DEVICE_DENIED / WB_DEVICE_CANCELED / WB_DEVICE_EXPIRED：停止；只有用户明确重试后 login --login-retry。
- WB_DEVICE_BUSY：状态正在更新或签发中，稍后查原请求，不能假报取消成功。
- WB_DEVICE_NETWORK_ERROR / WB_DEVICE_SERVICE_UNAVAILABLE / HTTP 429、5xx：保留原请求，稍后查询，禁止自动新建授权。
- WB_DEVICE_NOT_SUPPORTED：后端未支持新接口，停止并说明需配套发布，不回退 localhost。
- WB_DEVICE_CONSUMED：授权已领取并刷新，先检查已保存凭证；不把旧码用于恢复刷新链。
- WB_AUTH_ENVIRONMENT_MISMATCH：恢复原环境结束旧授权后再切换，不能混用测试/生产凭证。
- WB_AUTH_CREDENTIAL_SAVE_FAILED：检查私有目录写入权限后查询原授权，服务端同一次凭证可恢复，不新建授权。
- WB_AUTH_BUSY：另一个授权短命令正在执行，稍后查询原请求，不修改锁文件。
- WB_AUTH_REQUEST_CHANGED：原监控对应的授权已被其他请求替换，停止旧监控，先处理用户当前意图；不能用新请求继续旧生成任务。
- awaiting_authorization 且 waitTimedOut=true：只有当前监控窗口结束，在有效期内接续 action.waitCommand；不得当作成功、自动换码或要求用户回复“已完成”。
- 后台任务 running 或一次 TaskOutput 超时：继续等待原宿主任务 ID，不新启监控、不结束用户任务。宿主确实终止才说明生命周期限制，不能声称已退出的模型仍会自动继续。


- `lastFrameError`：仅附属尾帧归档/下载失败，主视频已成功时仍正常交付；有归档引用可按原 taskId 恢复下载，无引用则说明尾帧不可用。不得重试付费生成或安装抽帧工具。


## 1.0.18 扩展结果错误

- `metadataError=WB_RESULT_METADATA_INVALID`：公开 metadata 格式、大小或深度不符合约定，仅扩展数据不可用，主成品照常交付；不要重试生成。
- `artifactErrors`：清单或个别资源归档/下载失败，包含资源 id 和 errorCode。`WB_RESULT_ARTIFACTS_INVALID` 表示上游清单不符合约定；`WB_RESULT_ARTIFACT_UNAVAILABLE` 表示归档不存在或临时导出失败。CLI 也可能报告 WB_DOWNLOAD_FAILED/WB_RESULT_INVALID；保留已下载文件与 ZIP，不将主任务改成失败。
- 已有归档引用只用原 taskId 恢复；归档本身失败时不靠重复下载补造，不自动重新生成、重新登录或扫描其他 URL。非法/跨任务的资源入口不得携带 Token 请求。
