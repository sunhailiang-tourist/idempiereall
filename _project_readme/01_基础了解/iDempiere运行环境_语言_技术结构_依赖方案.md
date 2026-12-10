# iDempiere 运行环境、语言、技术结构与依赖方案

记录日期：2026-12-09  
对象：本仓库 `idempiereall`（iDempiere 13 开发线，`13.0.0-SNAPSHOT`，社区代号 Orion）  
本机：macOS 26.7.1，Apple Silicon（`arm64`），10 核，16 GB 内存

这份说明只覆盖「这套代码是什么、用什么跑、模块怎么拼、依赖从哪来、本机怎么把它跑起来」。业务单据（销售订单、发票、物料）不在这里展开。

---

## 1. 仓库是什么

`idempiereall` 不是一个单独的可执行文件，而是一套 **ERP / CRM / SCM** 源码工作区，核心是社区版 iDempiere。界面、菜单、窗口、字段、流程大部分不写死在页面里，而是记在数据库的 **应用字典（Application Dictionary）** 里，Java 运行时按字典把界面画出来。

仓库顶层：

| 路径 | 职责 |
|---|---|
| `idempiere/` | 上游 iDempiere 13 源码。Maven 多模块，OSGi 插件 |
| `downloads/` | 离线材料：制造插件 MFG2、中文语言包导入痕迹、种子库 jar、一份 Windows 版 PostgreSQL（本机不用） |
| `tools/` | 本仓库自备工具：汉化包、Maven 阿里云镜像、容器用的环境变量模板 |
| `runtime/` | 本机部署时写下的运行日志（PostgreSQL 启动日志） |
| `_project_readme/01_基础了解/` | 本说明所在目录 |

`downloads/idempiere-release-13.tar.gz` 是 **源码包**，解开后仍是 Maven 工程，不能直接当服务器启动。可运行的服务器要由 `mvn verify` 打出产品，或使用官方已打包的 server zip。本机走的是前者，并且补了 Apple Silicon 产品。

历史上有一份 Windows 构建日志 `build.log`（路径曾在 `D:/workspace/...`）。那次构建在解析 P2 目标平台时失败，原因是 `Unable to establish loopback connection`，没有产出可运行服务器。本机是重新安装工具链后从源码构建。

---

## 2. 本机运行环境（已安装并核对）

iDempiere 13 锁死的运行时是 **Java 17**。数据库官方主路径是 **PostgreSQL**，Oracle 只是另一条驱动，本机不部署 Oracle。

| 角色 | 本机实际 | 来源 |
|---|---|---|
| JDK | OpenJDK **17.0.21.1**，Homebrew，`aarch64` | `brew install openjdk@17` |
| 构建 | Apache Maven **3.9.6**（放在 `runtime/apache-maven-3.9.6`） | 华为云镜像的官方二进制包。Homebrew 的 Maven 3.10.2 不能用，见下方说明 |
| 数据库 | PostgreSQL **16.16**，Homebrew，`aarch64-apple-darwin` | `brew install postgresql@16` |
| 应用服务器 | 构建产品内嵌 **Eclipse Jetty 12.0.25**（EE8） | 不单独安装 |
| 模块运行时 | Eclipse Equinox OSGi，平台线 **Eclipse 4.29 / 2023-09** | 构建时从 P2 拉取 |
| Web 界面 | ZK **10.3.0.1** | P2：`idempiere.github.io` 上的 zk 仓库 |
| 操作系统 | macOS 26.7.1 | 宿主机 |

本机路径：

| 项 | 位置 |
|---|---|
| `JAVA_HOME` | `/opt/homebrew/opt/openjdk@17/libexec/openjdk.jdk/Contents/Home` |
| Maven | `runtime/apache-maven-3.9.6`（构建用这一份） |
| PostgreSQL 程序 | `/opt/homebrew/opt/postgresql@16/bin` |
| PostgreSQL 数据目录 | `/opt/homebrew/var/postgresql@16` |
| PostgreSQL 日志 | `runtime/postgres.log` |
| 监听 | PostgreSQL `127.0.0.1:5432`；应用 HTTP `8080`、HTTPS `8443` |

`openjdk@17` 是 keg-only，不会自动进 PATH。每次开新终端要自己把 `JAVA_HOME` 和 PostgreSQL 的 `bin` 加到 PATH（见第 8 节）。

Homebrew 当前公式装上的是 Maven **3.10.2**。用它跑 Tycho 4.0.8 会在加载扩展时失败：`No implementation for MavenTargetLocationFactory was bound`。这是新 Maven 和 Tycho 4.0.8 的注入绑定不兼容，不是源码错误。本机因此改用 Apache Maven **3.9.6**，解压在 `runtime/apache-maven-3.9.6`，构建命令都指向这份 `bin/mvn`。

PostgreSQL 由 Homebrew `initdb` 建库，本机认证是 **trust**（本机连接不校验密码）。另外建了一个超级用户角色 `postgres` / 密码 `postgres`，给 iDempiere 安装程序当数据库管理员用。业务库用户按种子约定是 `adempiere` / `adempiere`，库名 `adempiere`。这些是本地开发默认值，不能拿到公网环境用。

官方 Docker 镜像 `idempiereofficial/idempiere:13-release` 只有 `linux/amd64`，里面装的是 SourceForge 上的 Linux x86_64 服务器包。这台机器是 Apple Silicon，那条镜像要靠模拟跑，而且镜像里的发布包旧于本仓库 `migration/iD13`（脚本一直写到 2026-11）。所以本机选择：**本机 JDK + 本机 PostgreSQL + 从这份源码打出 macOS aarch64 产品**。

---

## 3. 语言与代码规模

统计范围是 `idempiere/`（不含各模块 `target/`）。

| 语言 / 载体 | 大约数量 | 用在哪 |
|---|---|---|
| Java | 4550 个 `.java` | 业务内核、ZK 界面、安装、服务、报表、Web Service |
| SQL | 5703 个 `.sql` | PostgreSQL / Oracle 函数，以及 `migration/` 版本脚本 |
| XML | 273 | OSGi `plugin.xml`、ZK 页面与配置、Maven POM、P2 target |
| JavaScript / CSS | 44 `.js`、21 `.css` | 图表、透视表等前端小部件（Billboard、Pivot） |
| ZUL | 62 | ZK 的页面描述 |
| Shell / Bat | 69 `.sh`、58 `.bat` | 安装、导入种子库、备份、启停 |
| Properties / FTL | 77 `.properties`、111 `.ftl` | 安装文案、代码生成模板 |
| Python | `tools/`、`downloads/langpack/` | 汉化 SQL 生成，不参与服务器主进程 |

Java 几乎都堆在两个插件里：

| 模块 | Java 文件数 | 含义 |
|---|---|---|
| `org.adempiere.base` | 2914 | 数据模型、会计、工作流、单据、字典运行时 |
| `org.adempiere.ui.zk` | 603 | 浏览器界面 |
| `org.adempiere.base.process` | 197 | 标准业务过程（过账、生成单据等） |
| `org.idempiere.test` | 184 | 测试，默认 `skipTests=true`，不参与出包 |
| 其余插件 | 各几十个以内 | 报表、安装、Web Service、复制、支付等 |

没有 Node 前端工程，没有 Python 后端。浏览器里看到的页面是 ZK 在服务器上生成的，不是一套独立的 React/Vue 应用。

---

## 4. 技术结构

### 4.1 一次请求怎么走

```mermaid
flowchart LR
  browser["浏览器"] --> jetty["Jetty 12<br/>HTTP 8080 / HTTPS 8443"]
  jetty --> zk["ZK 10 WebUI<br/>/webui"]
  zk --> dict["应用字典<br/>AD_Window / AD_Tab / AD_Field / AD_Process"]
  zk --> svc["OSGi 服务<br/>Equinox"]
  svc --> model["org.adempiere.base<br/>PO 模型 / 单据 / 会计 / 工作流"]
  model --> pool["HikariCP 7.0.2"]
  pool --> pg["PostgreSQL 16<br/>库 adempiere"]
  dict --> pg
```

要点：

1. **OSGi / Equinox** 把系统拆成可热插拔的 bundle。主产品 ID 是 `org.adempiere.server.product`。
2. **Jetty** 嵌在 OSGi 里提供 HTTP，不需要外置 Tomcat。
3. **ZK** 负责登录页和窗口。登录路径在代码里写的是 `/webui`。
4. **应用字典在数据库里**。改一个窗口的字段，多数时候是改 `AD_*` 表，而不是改 Java 页面。
5. **Java 模型** 在 `org.adempiere.base` 的 `org.compiere.model` 一带：持久化对象（PO）、单据（订单、发票、出入库）、会计、工作流。
6. **Callout**（`org.adempiere.base.callout`）在用户改字段时立刻算金额、带出默认值。
7. **Process**（`org.adempiere.base.process`）是菜单里点下去跑的业务过程。
8. 连接池是 **HikariCP 7.0.2**，JDBC 驱动是 **PostgreSQL 42.7.8**。进程内缓存还有 **Caffeine 3.1.8**；要多节点共享缓存时才挂 **Hazelcast 5.3.7**。

`org.adempiere.base` 里业务包的分工：

| 包 | 内容 |
|---|---|
| `org.compiere.model` | 生成模型和手写业务模型（订单、业务伙伴、物料、会计） |
| `org.compiere.acct` | 过账 |
| `org.compiere.wf` | 工作流 |
| `org.compiere.process` | 内核流程 |
| `org.compiere.report` / `print` | 打印与报表骨架 |
| `org.compiere.db` | 数据库方言入口 |
| `org.adempiere`、`org.eevolution`、`org.idempiere` | 后续社区扩展的模型与服务 |

### 4.2 模块地图

父工程是 `idempiere/pom.xml`（`org.idempiere.main`），版本属性在 `idempiere/org.idempiere.parent/pom.xml`：`revision=13.0.0-SNAPSHOT`，`jdk.version=17`，`tycho.version=4.0.8`，`zk.version=10.3.0.1`。一共约 60 个 Maven 模块，打包类型是 Tycho 的 `eclipse-plugin` / `eclipse-feature` / `eclipse-repository`。

**业务内核**

| 模块 | 作用 |
|---|---|
| `org.adempiere.base` | 模型、会计、工作流、工具 |
| `org.adempiere.base.callout` | 界面字段联动 |
| `org.adempiere.base.process` | 标准业务过程 |
| `org.adempiere.plugin.utils` | 插件安装、2Pack 之后的公共工具 |
| `org.apache.ecs` | 老的 HTML 生成库，打印和部分页面还在用 |

**安装与服务器**

| 模块 | 作用 |
|---|---|
| `org.adempiere.install` | 图形安装和静默安装（`silent-setup`） |
| `org.adempiere.server` + `org.adempiere.server-feature` | 服务器产品、Jetty 配置、种子库下载、Unix/Windows 脚本 |
| `org.idempiere.jetty.osgi.boot.fragment` | 把 Jetty 接到 OSGi HTTP |
| `org.idempiere.p2` | 打出可运行产品，并发布 P2 仓库 |
| `org.idempiere.eclipse.platform-feature` | 带上 Equinox 平台 |
| `org.idempiere.equinox.p2.director-feature` | 运行后还能用 P2 再装插件 |

**Web 界面**

| 模块 | 作用 |
|---|---|
| `org.adempiere.ui` | 与具体 UI 技术无关的界面服务 |
| `org.adempiere.ui.zk` + `org.adempiere.ui.zk-feature` | ZK WebUI 本体 |
| `org.idempiere.zk-feature` 及 `zk.extra` / `zk.billboard` / `zk.billboard.chart` / `zk.datatable` / `zk.pivot` | 图表（Billboard）、数据表、透视表 |
| `org.idempiere.keikai` | 电子表格 |
| `org.idempiere.zk.breeze.theme`、`org.idempiere.zk.iceblue_c.theme` | 两套皮肤 |
| `org.idempiere.printformat.editor` | 打印格式编辑器 |
| `org.idempiere.ui.sso.oidc` | OpenID Connect 登录 |

**数据库**

| 模块 | 作用 |
|---|---|
| `org.compiere.db.postgresql.provider` | PostgreSQL 方言与驱动封装 |
| `org.compiere.db.oracle.provider` | Oracle 方言。驱动 `ojdbc17` **23.26.0.0.0** |
| `org.compiere.db.provider-feature` | 把两个驱动打进产品 |
| `org.idempiere.tablepartition` | 大表分区 |
| `idempiere/db/postgresql`、`idempiere/db/oracle` | 函数和运算符脚本，不参与 Java 编译 |
| `idempiere/migration/` | 按版本积累的结构变更。当前线是 `iD13` |

**外围能力（默认进产品，可以按部署关掉）**

| 模块 | 作用 | 关键库 |
|---|---|---|
| `org.idempiere.webservices` + `webservices.resources` | SOAP / REST | Apache CXF **3.6.5** |
| `org.adempiere.report.jasper` + `jasper.library` | 报表 | JasperReports **6.21.0** |
| `org.idempiere.hazelcast.service` | 集群缓存 | Hazelcast **5.3.7** |
| `org.adempiere.replication` + `replication.server` | 库间复制 |
| `org.adempiere.payment.processor` | 支付处理插件位 |
| `org.adempiere.pipo` + `pipo.handlers` | Pack In / Pack Out，用 XML 包搬字典和配置 |
| `org.idempiere.felix.webconsole` | Apache Felix Web Console，用来查看和安装 OSGi bundle |
| `org.idempiere.bouncy.castle-feature` | Bouncy Castle 加密提供者 |

**构建专用（不会变成业务窗口）**

| 模块 | 作用 |
|---|---|
| `org.idempiere.parent` | 父 POM、Tycho、仓库、目标环境 |
| `org.idempiere.p2.targetplatform` | 目标平台：Eclipse 平台包 + Maven 依赖清单 |
| `org.idempiere.maven.to.p2` | 把普通 Maven 构件转成 OSGi 能吃的 P2 |
| `org.idempiere.p2.repackaged` | 重新打包的第三方包 |
| `org.idempiere.javadoc` | Javadoc |
| `coverage-report` | JaCoCo 覆盖率汇总 |
| `org.idempiere.test` | 测试插件 |

### 4.3 数据和迁移

种子库不是 SQL 文件堆出来的，而是一个 dump：

- 构建时 `org.adempiere.server-feature` 用 `download-maven-plugin` 下载  
  `https://raw.githubusercontent.com/idempiere/binary.file/master/database/13/Adempiere_pg.jar`  
  放到 `data/seed/`
- 安装程序调用 `utils.unix/postgresql/ImportIdempiere.sh`，用 `psql` 灌进空库
- 库用户 `adempiere` 的 `search_path` 设为 `adempiere, pg_catalog`
- 种子灌完之后，若代码比种子新，再用 `migration/iD13/postgresql/*.sql` 按文件名时间顺序补

`migration/` 里还留着 `i4.1` 到 `iD12` 的历史脚本。新环境只需要「种子 + 比种子新的 iD13 脚本」，不必从 4.1 重放。

种子库自带演示账套。社区约定的登录是：

| 用户 | 密码 | 用途 |
|---|---|---|
| `SuperUser` | `System` | 系统客户端，维护字典 |
| `GardenAdmin` | `GardenAdmin` | GardenWorld 演示公司管理员 |
| `GardenUser` | `GardenUser` | GardenWorld 演示公司普通用户 |

登录页可选角色和客户端。组织、仓库、会计科目都在 GardenWorld 这套演示数据里。

---

## 5. 依赖方案

依赖分三条管道，不要混成「一个 package.json / 一个 requirements.txt」。

### 5.1 构建工具链：Maven + Tycho

- Maven 只负责反应器顺序、插件生命周期。
- **Tycho 4.0.8** 负责按 OSGi `MANIFEST.MF` 编译，而不是按普通 Maven `dependencies`。
- 父 POM 里 profile `buildIdempiere` 默认开启。
- 编译级别 `JavaSE-17`，源码目录约定是每个插件下的 `src/`（ZK 插件还有 `WEB-INF/src`）。
- 测试模块默认跳过。要跑测试必须自备数据库并显式 `-DskipTests=false`。

本机构建命令：

```bash
export JAVA_HOME="/opt/homebrew/opt/openjdk@17/libexec/openjdk.jdk/Contents/Home"
export PATH="$JAVA_HOME/bin:/opt/homebrew/opt/postgresql@16/bin:$PATH"
export MAVEN_OPTS="-Xmx3g -Djava.net.preferIPv4Stack=true"
cd idempiere
../runtime/apache-maven-3.9.6/bin/mvn -s ../runtime/settings-build.xml verify -DskipTests
```

仓库里原有 `tools/settings-aliyun.xml`，只把 **Maven Central** 指到阿里云。本机 Java 17 访问这个镜像时 TLS 会随机被对端掐断（`SSL peer shut down incorrectly`），同一条地址用 curl 却正常。镜像 id 必须继续叫 `aliyun-public`：本地仓库里的构件是按这个 id 登记的，换成别的 id，Maven 会把已经下好的 jar 当成「文件在，但当前仓库不可用」再去重下。实际构建用 `runtime/settings-build.xml`（id 仍是 `aliyun-public`）。个别构件失败时，`runtime/fill-maven-miss.py` 按日志坐标用 curl 补进 `~/.m2`（先阿里云，不行再华为云）再重试。驱动脚本是 `runtime/build-server.sh`。Eclipse P2 和 iDempiere 自己的二进制仓库不走这个镜像。

### 5.2 OSGi 目标平台：P2

目标平台文件：

- `idempiere/org.idempiere.p2.targetplatform/org.idempiere.p2.targetplatform.target`
- 生成它的底稿是同目录的 `base.target` 和 `maven.locations.target`

`base.target` 从这些 P2 仓库取 Equinox、ZK、以及重新打包的第三方 bundle：

| 仓库 | 内容 |
|---|---|
| `https://download.eclipse.org/eclipse/updates/4.29` | Eclipse 平台 / Equinox（属性名 `idempiere-equinox-url`） |
| `https://idempiere.github.io/binary.file/p2.zk/10.3.0.1` | ZK 10.3.0.1 |
| `https://idempiere.github.io/binary.file/p2.repackaged/12.0.1` | CXF、Jetty 片段、PDFBox、Felix Web Console 等重新打包件 |

`maven.locations.target` 把 Maven Central 上的 jar 包成 OSGi bundle 放进目标平台。版本以这个文件为准，例如：

| 库 | 版本 | 作用 |
|---|---|---|
| Jetty（`jetty-ee` 等） | 12.0.25 | HTTP 服务器 |
| PostgreSQL JDBC | 42.7.8 | 连接 PostgreSQL |
| Oracle JDBC `ojdbc17` | 23.26.0.0.0 | 连接 Oracle |
| HikariCP | 7.0.2 | 连接池 |
| Caffeine | 3.1.8 | 本地缓存 |
| JasperReports | 6.21.0 | 报表 |
| Apache CXF `cxf-core` | 3.6.5 | Web Service |
| Guava | 33.4.8-jre | 通用工具 |
| Hazelcast | 5.3.7 | 在 `org.idempiere.hazelcast.service/pom.xml` 里单独 copy 到 `lib/` |

父 POM 还声明了这些 Maven 仓库：Maven Central、Jaspersoft（报表）、ZK 的 `mavensync.zkoss.org`、iDempiere 的 `binary.file/maven.zk`、Clojars、Atlassian 第三方库。日常解析以目标平台为准，这些仓库是补位。

### 5.3 产品组装

`org.idempiere.p2` 在 `package` 阶段：

1. 发布 P2 仓库
2. `tycho-p2-director-plugin` 按操作系统物化产品  
   `org.idempiere.p2/target/products/org.adempiere.server.product/<os>/<ws>/<arch>/`
3. 再跑一次 P2 director，把 `org.eclipse.equinox.p2.director` 和 `org.idempiere.equinox.p2.director.feature` 装进产品，这样运行后还能装插件

上游原来只物化三个平台：

- `linux/gtk/x86_64`
- `win32/win32/x86_64`
- `macosx/cocoa/x86_64`

本机是 `macosx/cocoa/aarch64`。只靠那三个平台，打出来的 SWT 本地库和启动器是 Intel Mac 的，在这台 Apple Silicon 上起不来。因此本仓库做了两处本地构建调整（只影响「打出本机可运行产品」，不改业务代码）：

- `idempiere/org.idempiere.parent/pom.xml`：目标环境增加 `macosx / cocoa / aarch64`
- `idempiere/org.idempiere.p2/pom.xml`：增加对应的 director 安装步骤

本机产品目录：

```text
idempiere/org.idempiere.p2/target/products/org.adempiere.server.product/macosx/cocoa/aarch64/
```

### 5.4 不在这条链上的东西

| 材料 | 处理 |
|---|---|
| `downloads/postgresql-17.12-1-windows-x64-binaries.zip` | Windows 二进制，macOS 不能用。本机用 Homebrew PostgreSQL 16 |
| `downloads/extra-jars/Adempiere_pg.jar` | 约 9.5 MB，和 GitHub 上 13 版种子体积相符，可作为种子下载失败时的本地副本 |
| `downloads/mfg2-src` | 制造二级插件，见第 6 节。它的 `pom.xml` 仍写着父版本 `7.1.0-SNAPSHOT`，不能直接跟 13 的反应器一起编 |
| `downloads/mfg2-src/org.idempiere.mfg2_13.0.0.qualifier.jar` | 已经编好的 MFG2 13 插件，应在服务器起来后用 Felix 控制台安装 |
| Docker 官方镜像 | 仅 amd64。本机不用它来跑这份源码 |

---

## 6. 本仓库相对上游多出来的部分

这些不是 iDempiere 核心反应器的一部分，服务器第一次起来时也不包含它们。

### 6.1 汉化 `tools/hanhua-kit`

iDempiere 的界面译文在数据库 `AD_*_Trl` 表里，种子库没有中文。`hanhua.sh` 做四件事：补翻译行、把 `zh_CN/*.xml` 写进 `*_Trl`、打开 `AD_Language.zh_CN` 的系统语言和登录语言开关、跑 `SynchronizeTerminology.sql` 把元素译文扩散到字段和菜单。只动翻译表，不动业务单据。语言包来源是 Gitee `wenbin151/chinese-translation`（包内说明为 v10 / 2023-02），对 13 的新词条覆盖不全。

服务器和库都就绪之后：

```bash
cd tools/hanhua-kit
./hanhua.sh -h 127.0.0.1 -p 5432 -d adempiere -U adempiere -w adempiere
```

然后重启应用，登录页语言选「简体中文 (CN)」。

### 6.2 制造插件 MFG2

`downloads/mfg2-src` 是 Libero Manufacturing 迁到 iDempiere 的二级制造插件（BOM、工单）。说明见该目录 `README.txt`，上游仓库 `https://github.com/logilite/org.idempiere.mfg2`。安装方式是服务器启动后，在 Felix Web Console 里安装 `org.idempiere.mfg2_13.0.0.qualifier.jar`。`tools/gen-mfg-trl.py` 和 `downloads/langpack/mfg-*.sql` 是给这个插件补中文的，要在插件和汉化都进库之后再执行。

### 6.3 其他工具

| 文件 | 作用 |
|---|---|
| `tools/idempiereEnv.properties` | 容器部署用的环境变量样本（`IDEMPIERE_HOME=/opt/idempiere-server`，数据库主机名 `idempiere-pg`）。本机裸跑要改成 `127.0.0.1` |
| `tools/apply-pending-migrations.sh` | 补跑还没进库的迁移脚本 |
| `tools/http-proxy.py` | 把本机一个端口转到 `127.0.0.1` 的另一个端口。`.claude/launch.json` 里用它把 8084 转到 8080 |
| `tools/port-forward.py` | 端口转发 |
| `tools/settings-aliyun.xml` | Maven 镜像，只给构建用 |

---

## 7. 端口、账号、目录约定

| 项 | 值 |
|---|---|
| Web | `http://127.0.0.1:8080/webui/` |
| HTTPS | `https://127.0.0.1:8443/webui/`（安装程序会生成自签证书，浏览器会警告） |
| 数据库 | `127.0.0.1:5432`，库 `adempiere`，用户 `adempiere` / `adempiere` |
| 数据库管理员 | 用户 `postgres` / `postgres` |
| 系统登录 | `SuperUser` / `System` |
| 演示公司登录 | `GardenAdmin` / `GardenAdmin` |
| 应用主目录 | 物化产品的 `macosx/cocoa/aarch64` 目录，里面会有 `idempiere-server.sh`、`silent-setup.sh`、`idempiereEnv.properties` |

---

## 8. 本机安装与启动步骤

下面是这台机器上已经执行和接着要执行的步骤。工具链和数据库已经完成；源码构建耗时最长，完成后再做静默安装和启动。

### 8.1 安装工具链（已完成）

```bash
brew install openjdk@17 maven postgresql@16
```

核对结果：Java `17.0.21.1`，PostgreSQL `16.16`。Homebrew 同时装了 Maven 3.10.2，但构建不用它，改用 `runtime/apache-maven-3.9.6`（`mvn -version` 显示 3.9.6，Java 17）。

### 8.2 启动数据库（已完成）

```bash
export PATH="/opt/homebrew/opt/postgresql@16/bin:$PATH"
pg_ctl -D /opt/homebrew/var/postgresql@16 \
  -l runtime/postgres.log start
psql -d postgres -c "ALTER ROLE postgres WITH LOGIN SUPERUSER PASSWORD 'postgres';"
```

`pg_isready` 返回 `5432 accepting connections`。数据目录在第一次 `brew install` 时已经 `initdb`。

重启电脑后，数据库不会自动起来（没有用 `brew services`）。需要时重新执行上面的 `pg_ctl start`。

### 8.3 从源码打出本机产品（进行中）

命令见第 5.1 节。成功标志是目录里出现可执行的 `idempiere` 启动器和 `silent-setup.sh`：

```text
idempiere/org.idempiere.p2/target/products/org.adempiere.server.product/macosx/cocoa/aarch64/
```

第一次构建要下载 Eclipse 平台、ZK、Jetty 和全部 Maven 依赖，体积大，时间取决于到 `download.eclipse.org`、`idempiere.github.io` 和阿里云 Maven 的速度。失败时看构建日志里第一个 `BUILD FAILURE`，常见原因是 P2 仓库连不上，而不是业务代码编译错误。

### 8.4 静默安装并灌种子库（构建成功后执行）

在产品目录写 `idempiereEnv.properties`（不要用 `tools/` 里那份容器主机名），然后：

```bash
export JAVA_HOME="/opt/homebrew/opt/openjdk@17/libexec/openjdk.jdk/Contents/Home"
export PATH="$JAVA_HOME/bin:/opt/homebrew/opt/postgresql@16/bin:$PATH"
cd idempiere/org.idempiere.p2/target/products/org.adempiere.server.product/macosx/cocoa/aarch64
# 确认 idempiereEnv.properties 里：
#   ADEMPIERE_DB_SERVER=127.0.0.1
#   ADEMPIERE_DB_PORT=5432
#   ADEMPIERE_DB_NAME=adempiere
#   ADEMPIERE_DB_USER=adempiere
#   ADEMPIERE_DB_PASSWORD=adempiere
#   ADEMPIERE_DB_SYSTEM=postgres
#   ADEMPIERE_DB_TYPE=PostgreSQL
#   ADEMPIERE_WEB_PORT=8080
#   ADEMPIERE_SSL_PORT=8443
./silent-setup.sh
```

`ADEMPIERE_DB_EXISTS=N` 时，安装程序会建角色、建库、灌入 `data/seed/Adempiere_pg.dmp`。种子导入通常要几分钟到十几分钟。

### 8.5 启动与停止

```bash
./idempiere-server.sh          # 前台，日志打在终端
# 或产品自带的 nohup 脚本，名称以产品目录里的 sh 为准
```

浏览器打开 `http://127.0.0.1:8080/webui/`。能看到登录页即表示 Jetty、OSGi 和数据库三者都通了。

停止：在服务器终端 `Ctrl+C`，或按产品目录里的停止脚本。停数据库：

```bash
pg_ctl -D /opt/homebrew/var/postgresql@16 stop
```

### 8.6 构建完成后的收尾（按需）

1. 若种子比 `migration/iD13` 旧，执行 `tools/apply-pending-migrations.sh` 把未入账的脚本补上。
2. 要中文界面，跑第 6.1 节的 `hanhua.sh`，然后重启服务器。
3. 要制造模块，在 Felix Web Console 安装 `downloads/mfg2-src/org.idempiere.mfg2_13.0.0.qualifier.jar`，再考虑 MFG 的中文 SQL。

---

## 9. 本机落地状态（2026-12-09）

| 步骤 | 状态 |
|---|---|
| JDK 17.0.21.1 | 已安装。架构 `aarch64` |
| Maven | 构建用 `runtime/apache-maven-3.9.6`。Homebrew 的 3.10.2 不能配 Tycho 4.0.8 |
| PostgreSQL 16.16 | `127.0.0.1:5432` 在听。库 `adempiere` 已灌种子，约 1075 张表 |
| 产品 | `idempiere/org.idempiere.p2/target/products/org.adempiere.server.product/macosx/cocoa/aarch64/Eclipse.app` |
| 服务器 | `idempiere-server.sh` 已启动。`http://127.0.0.1:8080/webui/` 返回 HTTP 200 |
| 登录 | `SuperUser` / `System`，演示公司 `GardenAdmin` / `GardenAdmin` |

Java 访问阿里云 Maven 时 TLS 会随机断开，一次只丢一个构件。`runtime/build-server.sh` 用 curl 把这个构件补进 `~/.m2`，再用 `-rf :失败的模块` 接着编，不再从第 1 个模块重来。P2（GitHub / Eclipse）走本机 Clash `127.0.0.1:7890`，直连会在一两兆后停住。

Apple Silicon 的产品目录默认没有安装脚本。`org.adempiere.server-feature/build.properties` 已补上 `root.macosx.cocoa.aarch64`。当前这次产品是把已打好的 Mac 脚本解进 `Eclipse.app/Contents/Eclipse` 后做的静默安装。

然后按第 8.4、8.5 节做静默安装、灌种子库、启动。登录地址是 `http://127.0.0.1:8080/webui/`。
