# iDempiere 汉化工具包（zh_CN）

把整个 `hanhua-kit` 文件夹拷到目标服务器（或任意能连目标数据库的机器），执行一条命令完成汉化。

## 原理（与本机汉化完全一致）

iDempiere 的界面翻译存在数据库 `AD_*_Trl` 表里（种子库不带中文数据）。本工具复刻官方 `TranslationImpExp` 进程的算法：

1. **克隆翻译行**：对每张 `*_Trl` 表，从基表补插缺失行（`IsTranslated='N'`）——等价官方 `MLanguage.addTable`
2. **写入译文**：解析语言包 XML，逐行 `UPDATE <表>_Trl SET 列='中文' WHERE 主键=id AND AD_Language='zh_CN'`——等价官方 `TranslationHandler`
3. **打开语言开关**：`AD_Language.zh_CN` 置 `IsSystemLanguage='Y'`（系统维护翻译）+ `IsLoginLocale='Y'`（登录页下拉可见）
4. **同步术语**：执行官方 `SynchronizeTerminology` SQL，把 AD_Element 的翻译传播到字段/菜单/窗口（这一步让覆盖量提升一个数量级）
5. 重启应用后生效

整个过程只写 `*_Trl` 表和 `AD_Language` 两个标志，不碰任何业务数据，可重复执行（幂等）。

## 前提

- 目标 iDempiere **PostgreSQL** 版（Oracle 版需改用 Oracle 语法，未包含）
- `AD_Language` 里已有 zh_CN 记录（iDempiere 全版本种子自带，无需手动加）
- 执行机器有：bash、python3、psql（或 docker）

## 用法

**裸机/Linux 服务器（psql 可直连数据库）：**

```bash
cd hanhua-kit
./hanhua.sh -h 127.0.0.1 -p 5432 -d adempiere -U adempiere -w 你的密码
```

**Docker 部署（psql 在 pg 容器里，宿主机没有 psql）：**

```bash
cd hanhua-kit
./hanhua.sh --psql-cmd "docker exec -i <pg容器名> psql -U <用户> -d <库名>"
```

Windows Git Bash 同样可用。执行完后重启 iDempiere 应用服务（`docker restart <app容器>` 或 `systemctl restart idempiere`），浏览器打开 WebUI，登录页语言选「简体中文 (CN)」。

## 常见问题

| 现象 | 原因 |
|------|------|
| 登录页语言下拉里没有中文 | `IsLoginLocale` 没开（脚本第 4 步会自动开；若手动操作过需补：`UPDATE ad_language SET isloginlocale='Y' WHERE ad_language='zh_CN'`） |
| 部分窗口/菜单仍为英文 | 语言包（v10）未覆盖的新版词条；或该记录 IsCentrallyMaintained 关联未同步 |
| 业务数据（客户/产品名等）没翻译 | 语言包只覆盖系统字典；GardenWorld 业务数据翻译在原仓库 historic/ 目录，已停止维护 |

## 文件说明

| 文件 | 作用 |
|------|------|
| `hanhua.sh` | 一键驱动脚本 |
| `gen-trl-sql.py` | 生成导入 SQL（读目标库表结构元数据 + 语言包 XML） |
| `zh_CN/` | 中文语言包 66 个 XML（来源 Gitee wenbin151/chinese-translation，iDempiere 官方 wiki 认可的中文包，v10 / 2023-02） |
| `SynchronizeTerminology.sql` | 官方术语同步 SQL（取自 iDempiere 13 源码 processes_post_migration） |

## 更新翻译

该中文包由 idempiere-chinese-localization 组维护，版本随 iDempiere 大版本更新。将来换新包：从 Gitee 下载新 zip，替换 `zh_CN/` 目录内容，重跑 `hanhua.sh` 即可（导入是幂等的，重复执行安全）。
