# 会话、原生特征与 API 稳定性

## 单会话串行与恢复

复用基础技能的 `SolidWorksSession`、`get_com_member` 和 by-ref `VARIANT`，不要另建一套连接框架。多阶段脚本优先传入已有 session，避免为开关批处理状态重复创建 session。连接日志写“启动新实例”也可能只是获取活动对象失败后 Dispatch 了同一进程，应核对 PID 和文档。

互斥应覆盖实际 SolidWorks 进程/会话；仅按输出目录锁定不能阻止两个不同目录的脚本争用同一会话。任务内部 COM 必须串行。纯文件读取或分析可以独立执行。

批处理可暂设 `CommandInProgress=True`，必要时暂关特征树和图形更新；记录先前状态并在 `finally` 中恢复。不要把它视为加速保证或无响应的治疗方法。正常退出也要恢复可见模型和可用图形区；不必修改全局加载或安全设置。

长时间无输出时按顺序判断：

1. 读已知运行会话输出，核对该任务的 PID、CPU、响应状态和最后完成步骤。
2. 有桌面工具时检查当前窗口和模态框。本例 Welcome 窗口和 CAM 轻化提示都曾阻塞 COM；处理已确认的普通提示后再读日志。
3. 没有桌面工具时不伪造截图状态；仅用可用日志和进程证据定位。不要在一个仍执行的 COM 调用旁启动第二个修改脚本。
4. 证实某个任务脚本卡住时，只终止该脚本的已核实 PID，保留 SolidWorks 会话和保存文件；记录可能尚未完成的那一步并检查后再重试。
5. 若 SolidWorks 已退出，先从磁盘检查点恢复；若仍有未保存工作，不直接结束进程。一次恢复仍在相同位置失败，应缩小到最小步骤诊断或报告阻塞，不循环重启并全量重建。

关闭文档前核对实际路径、修改状态和所有权。相同 basename、不同目录的文件容易被错误关闭/复用；不要使用“关闭所有文档”清理用户会话。

**隐藏文档的排查。** 本机 2024 SP0.1 曾在隐藏零件上得到空的 `CreateLine` 返回值，随后 `InsertSketch` 出现 COM 异常。先在任务自有的可见小样上核对活动文档、基准面选择、活动草图和首条线段，再决定是否恢复批量生成。仅预加载引用件时可单独验证隐藏打开。不要把一处异常推广成所有 SolidWorks 版本都不能隐藏文档。

## 完整解析装配

SW2024 实测 `OpenDoc6` 装配类型为 2，选项 `1 | 64` 为 Silent 和 OverrideDefaultLoadLightweight；**不包含** LoadLightweight 位。打开后激活，再调用 `ResolveAllLightWeightComponents(False)`。这个接口的返回码不是 Python 布尔成功值；本例返回 0 时全部引用实际可解析。

```python
# 前提：s 是现有 SolidWorksSession；assembly_path 是已核实目标。
from sw_connect import VARIANT, pythoncom, get_com_member
from sw_assembly import _activate_model_document

errors = VARIANT(pythoncom.VT_BYREF | pythoncom.VT_I4, 0)
warnings = VARIANT(pythoncom.VT_BYREF | pythoncom.VT_I4, 0)
m = s.sw.OpenDoc6(str(assembly_path), 2, 65, '', errors, warnings)
if m is None:
    raise RuntimeError((errors.value, warnings.value))
if not _activate_model_document(s.sw, m):
    raise RuntimeError('Assembly activation failed')
resolve_code = m.ResolveAllLightWeightComponents(False)
# 随后逐项核查需要检查的组件的 GetModelDoc2、压缩状态和引用路径。
```

`GetComponents(False)` 返回包含嵌套组件的列表，`True` 仅顶层。`GetModelDoc2=None` 可能是轻化、压缩或未加载，不能直接当空零件忽略。预期压缩、虚拟组件和其他配置要登记状态；不是要求每个配置的所有组件均激活。

## 变换和坐标

- API 长度为米、角度为弧度。尺寸输入层显式换算，不能混用 mm 与 m。
- `Transform2.ArrayData` 共 16 项：9 项旋转、3 项平移、1 项比例、3 项保留。常用模型中比例为 1；任意输入需核查，不能默默归一化。
- 用 NumPy 列向量表示局部到全局旋转 `R` 时，本例赋值为 `[*R.T.flatten(), *position, 1, 0, 0, 0]`，外包 `VT_ARRAY | VT_R8`。
- `AddComponent(...,0,0,0)` 不保证实际原点重合。本例子装配被意外平移，必须显式设置变换并逐项读回比较。
- 对需要固定的静态新件：激活正确装配 → 选中该件 → 临时解除固定 → 写变换 → 读回 → 按设计固定。已有 Mate 的件优先改配合，不强改坐标让求解器冲突。
- 从活动根装配取得的嵌套组件 `Transform2` 已相对根装配，不能再乘一次父变换。对实体做全局求交时只变换一次；不要混入爆炸展示变换。

位置验证至少检查轴向、接触面和实例数量；矩阵读回相同不能证明机械位置正确。给变换检查使用与项目尺寸/公差相称的容差。

**本机动态 COM 的替代写法。** 若 `GetMathUtility().CreateTransform` 报“找不到成员”，对已解除固定且尚无配合的新组件，可复用其现有变换。下例沿用基础技能的 `VARIANT`、`pythoncom`，输入为上述 16 项数组。赋值后另取 `component.Transform2.ArrayData`，分别检查方向、平移和比例，求解后再读一次。

```python
pose = component.Transform2
if pose is None:
    raise RuntimeError("该实例没有可用变换")
pose.ArrayData = VARIANT(pythoncom.VT_ARRAY | pythoncom.VT_R8, list(values))
component.Transform2 = pose
```

在根装配中给子装配内部零件加配合时，先从目标子装配实例的 `GetChildren` 找到正确零件实例，再用其 `GetCorresponding` 映射面。筛选圆柱面和端面时同时核对轴向、轴心及半径或端面坐标。同半径孔有多个时，仅凭面积最大可能选到别的轴。配合后核对实例路径和端面是否仍贴合。

## 原生草图和特征

同一个中文 SolidWorks 环境中 COM 成员可能表现为属性，使用 `get_com_member`，不默认所有 `Get...` 都可直接调用。void API 不以返回 `False` 判失败；错误码和 by-ref/out 容器按实际绑定解包。

草图平面有自己的局部坐标。用 `ModelToSketchTransform` 将空间孔心变换到草图平面，核对法向和偏移符号；一组孔若不共面，应拆分建特征。本例直接画空间坐标曾导致方向错误风险。

在明确需要精确位置、避免推理吸附的自动绘制阶段暂设 `SketchManager.AddToDB=True`，结束恢复原值。已有圆孔扩孔时自动吸附会把新圆重新吸回旧圆，切除无新增材料而失败；不要扩大无关外形“绕过”失败。

中面拉伸、双向切除和偏移起点的长参数调用先核实端条件、深度是否为半深度及偏移方向。特征返回非空后还要检查体积/孔位变化及错误。对本来不该相交的切除，提前判定“无需切除”，不要吞掉所有 `None`。

**中面通孔回归样例。** 在本机 SW2024 SP0.1 中，草图位于 16 mm 厚刀盘中面时，`FeatureCut4` 的 `Sd=True, T1=9` 曾只切半厚，特征本身未报错。该件用 `Sd=False, T1=T2=1` 双向贯穿后，外径 208、内孔 96、8 个独立 Ø13 通孔的净体积为 `π × (104² − 48² − 8 × 6.5²) × 16 ≈ 410870.054 mm³`。新模型先用已知厚度的小样验证端条件。等厚板上无交叠的新圆孔可按截面积乘实际材料厚度核对去除量，并查两侧开口及孔位。阶梯孔、已有空腔或邻近多实体时按实际穿越区间与切除范围核对，不能套用整板厚度。

放样实测注意：轮廓按次序以 mark 1 选择；偏置平面返回对象可能不暴露 `GetFeature`，可记录创建前后特征树并定位新 `RefPlane`；sketch 包装的 feature 为空时可同样定位新增 `ProfileFeature`。不要盲取已有同名或最后一项替代新建验证。

外观实测使用 9 项显式 double 数组：`[R,G,B,Ambient,Diffuse,Specular,Shininess,Transparency,Emission]`。赋值后读回全部 9 项，并区分文档、特征、面和组件覆盖。不能只看 setter 没报错。

保存优先现有路径的 `Save3`/`session.save(model)`；另存或导出使用已核验的 SaveAs 封装。两者均记录错误/警告并检查实际路径。引用件以只读方式加载时，先处理引用装配的未保存状态，再关闭相关文档并按正确模式重新打开，不能假定保存成功。
