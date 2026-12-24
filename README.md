## 说明
本仓库为个人自用的 Surge 去广告模块整理索引，模块内容来自上游作者的公开仓库（杏九 xingjiu29、Hey-sayiwanna、ForestofTime、nekosayax、deanxizian/loon_to_surge 等），版权归原作者所有，本仓库不主张任何权利。整理方式为：每个 App 只选一个来源，统一命名为 [分类] App名，每日自动同步上游最新版，来源记录见 catalog.md。仅供个人学习使用，请勿商用；如原作者认为不妥，请联系删除。

# 个人 Surge 去广告模块库（私人使用，请勿公开分发）

- 每个 App 只选一个当前维护最活跃、效果最好的来源，来源记录在 catalog.json / catalog.md。
- Surge 里显示的命名统一为「[分类] App名」，不显示来源；分类统一为购物/餐饮/酒店/出行/视频/社交/资讯/银行。
- GitHub Actions 每天北京时间 02:30 自动同步上游最新模块，改名后写入 modules/。
- Loon 插件经转换后以 Surge 模块形式收录（见 catalog.json 的 type 字段）。

## 使用
1. 本仓库保持 Private。
2. Surge 里「模块 → 安装新模块 → 从 URL 安装」，链接格式：
   https://raw.githubusercontent.com/<你的用户名>/<仓库名>/main/modules/<分类>-<App>.sgmodule
   私有库需要在链接后加 ?token=...（GitHub 生成的临时 token 会过期），或改用 Surge 支持的带认证方式；只供个人使用。
3. 更新：Actions 自动同步后，在 Surge 模块页点更新即可。

## 维护
- 换来源/加 App：只改 catalog.json，下次同步自动生成。
- 上游失效：sync 日志会报 FAIL，换一个来源即可。
