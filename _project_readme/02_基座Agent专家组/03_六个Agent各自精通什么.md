# 03 六个 Agent 各自精通什么

记录日期：2026-12-09

六个 Agent 都只读 `expert` 的结果行。精通等于：该类问题只从下表指定的结果里取字段，取不到就由发言专家说「未分析」。

## 1. 发言专家

不保存业务数据。把问题收成结构查询、判断查询或现象追溯，引用结果编号，并提交 `02` 的核对程序。

结构查询的例子：某字段的 `DisplayLogic` 原文、某 Process 的类名、某接口是否扫到。  
判断查询的例子：某租户的会计模式是否已配置。  
现象追溯的例子：一张已给出单号的订单为什么没有凭证。模板见 `05`。

## 2. 基础配置

精通工作流 104 已列出的租户骨架：租户、组织、角色。

只读 `domain = base` 的甲类结果，以及规则编号属于基础规则的乙类结果。新建租户的回答只列出 Initial Tenant Setup 需要的参数是否已有乙类结果。不生成向 `AD_Client` 插入一行的步骤。官方租户窗口写明：在该窗口创建租户，安全和访问规则不会建立。

## 3. 业务配置

精通工作流 106、107、108、110 中归业务的节点，以及归类表里标成 `business` 的其他窗口。

已核对的节点：

| 来源 | 节点 |
|---|---|
| 106 | 业务伙伴组、付款条件、发票计划、催款、业务伙伴 |
| 107 | 仓库与货位（窗口 139，`M_Warehouse`）、计量单位、产品类别、产品、收入确认 |
| 108 | 价格表模式、价格表、折扣模式 |
| 110 | 税目、税率、费用 |

税使用的会计科目不在这里，归财务配置。

## 4. 财务配置

精通工作流 105，以及 110 里落到会计模式的科目。

已核对的对象：日历与期间、科目表、会计模式、总账类别。会计模式的甲类结果必须能打开 `C_AcctSchema`、`C_AcctSchema_Element`、`C_AcctSchema_Default`。期间控制只引用库里的 `AutoPeriodControl`、`Period_OpenHistory`、`Period_OpenFuture`。

财务配置不回答「改哪个过账类」。过账类的锁定结果由结构证据提供，财务回答可以引用 `locked`，不能把它写成修改步骤。

## 5. 结构证据

精通四块甲类结果，外加核心锁的乙类结果。

| 块 | 内容 |
|---|---|
| 字典与界面 | `AD_Window`、`AD_Tab`、`AD_Field` 的 `DisplayLogic`、`ReadOnlyLogic`、`MandatoryLogic`；菜单；角色窗口权限；`AD_UserDef_Win`、`AD_UserDef_Tab`、`AD_UserDef_Field` |
| 类绑定 | 字典或流程上的类名是否对应到源码路径。本仓库过账入口以 `Doc.java` 的表为准 |
| 接口与模块 | `/webui`；`org.idempiere.webservices` 中扫到的 SOAP。未扫到的端点是「未安装」，不写 REST |
| 核心锁 | 单据状态实现、`org.compiere.acct`、`org.compiere.wf`、Entity Type 为 Dictionary 的 `AD_*` 记录、手改表结构。命中则乙类状态为 `locked` |

`Doc.java` 中已写入本设计的单据对照：

| 表 | AD_Table_ID | 过账类 |
|---|---|---|
| C_Order | 259 | Doc_Order |
| M_InOut | 319 | Doc_InOut |
| C_Invoice | 318 | Doc_Invoice |
| C_Payment | 335 | Doc_Payment |
| C_Allocation | 390 | Doc_Allocation |

这张表是模板用的起点。分析程序仍要用当次库里的 `AD_Table` 核对表号。对不上则该跳为 `broken`，不用上表硬填。

## 6. 二开裁决

只读乙类结果和归类。输出一个阶梯级别，级别定义见 `04`。不改写其他结果。人未采纳的方案不进入 `expert.decision`。

## 7. 专员之间

专员之间没有消息。一条追溯由分析程序按模板写成多行乙类结果，发言专家按 `rule_id` 的顺序读取。不存在「财务专员请业务专员再想一下」。
