# solidworks-native-design

让 AI 编程助手（Codex、Claude Code 等）把**参考图或现有模型**做成 **SolidWorks 原生可编辑**的零件和装配体，并自己处理连接缺失、悬空、干涉、紧固件和传动结构，最后按证据验收交付。

它是一个“设计与验收方法”技能：告诉 AI 先做什么、怎么查错、什么才算真的通过。底层的 SolidWorks 操作（连接、草图、拉伸、装配、导出）交给开源的 [solidworks-automation](https://github.com/wzyn20051216/solidworks-automation-skill)。**两个要一起装。**

经验来自一台 AI 建模的旋耕机：85 种零件、625 个组件实例，补全了 PTO → 锥齿轮 → 链传动 → 刀辊的动力路径，新增件与相邻件 432 对实体交集检查为 0。

## 环境要求

- Windows + SolidWorks（在 2024 中文版上实测）
- Python 3，`pip install "pywin32>=305" "comtypes>=1.2.0"`
- 能在本机读写文件、运行脚本的 AI 编程助手

## 安装

**第 1 步：装基础技能 solidworks-automation（MIT）**

```
npx github:wzyn20051216/solidworks-automation-skill
```

**第 2 步：装本技能**，把整个 `solidworks-native-design` 文件夹放到和 solidworks-automation **同一级**的 skills 目录：

| 客户端 | 目录 |
|---|---|
| Codex | `%USERPROFILE%\.codex\skills\solidworks-native-design` |
| Claude Code | `%USERPROFILE%\.claude\skills\solidworks-native-design` |

```
git clone https://github.com/syjiaaaan/solidworks-native-design.git "%USERPROFILE%\.codex\skills\solidworks-native-design"
```

装好后重启客户端。

## 用法

在对话里直接说：

> 使用 solidworks-native-design 和 solidworks-automation。附件是 3 张参考图（整机 45°、细节、多视角），请在 SolidWorks 里重建可编辑的原生模型：先出几何规划并写明尺寸假设，先做接口和主形体，再做紧固件和传动；装配后做实体干涉检查并修复到 0 冲突，最后导出 STEP 和零件清单。

也可以用在已有模型上：“在现有 SLDASM 上补全传动并修复干涉”。

**想复现案例？** [examples/rotary-tiller](examples/rotary-tiller/) 里有案例原版的 3 张 AI 参考图，下载后按上面的话发给 AI 即可。

## 文件结构

| 文件 | 内容 |
|---|---|
| `SKILL.md` | 主流程：设计约定、实施路径、续作与完成条件 |
| `references/resume.md` | 中断、切号或已有工程的续作：核对进度、保留已验证工作、限制重做范围 |
| `scripts/check_checkpoint.py` | 只读比对检查报告里列出的 CAD 文件 SHA-256（仅标准库，不调 COM） |
| `references/session-and-api.md` | 单会话串行、卡死恢复、完整解析装配、变换坐标、原生特征 API 坑点 |
| `references/design-and-connections.md` | 接口先行、缺陷诊断表、螺栓/销轴、圆角倒角、补全传动 |
| `references/validation-and-delivery.md` | 特征状态检查、原生实体干涉检查、导出、迁移与打包校验 |
| `references/validated-case.md` | 旋耕机案例的实测数据与适用边界 |
| `agents/openai.yaml` | Codex 界面显示名和默认提示（其他客户端忽略） |
| `examples/rotary-tiller/` | 旋耕机案例的 3 张 AI 参考图 |

## 适用边界

- 参考图没有尺寸时，尺寸按比例推定，适合结构展示和继续修改，**不能当生产图纸**。
- 案例里的锥齿轮齿形、链条是近似的静态表达，不是可制造的传动设计模板。
- 静态实体检查、运动检查、强度校核、制造合格要分开验证，本技能不替你做强度计算。

## 许可证

MIT，见 [LICENSE](LICENSE)。依赖的 solidworks-automation 同为 MIT，版权归其作者。
