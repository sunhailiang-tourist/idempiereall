#!/bin/bash
# 用 Maven 3.9.6 打 iDempiere 产品。
# Java 直接访问阿里云时 TLS 会随机断开。Maven 只连本机 18081，
# 由 maven-curl-proxy.py 用 curl 去拉镜像。个别仍失败时，补进本地仓库再从断点模块续编。
# 不用 set -u：管线的退出码用 $? 取，避免未定义变量把重试循环打断。
# 第一个参数可传续编位置，例如 "-rf :org.idempiere.eclipse.platform.feature"。
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
export JAVA_HOME="/opt/homebrew/opt/openjdk@17/libexec/openjdk.jdk/Contents/Home"
export PATH="$JAVA_HOME/bin:/opt/homebrew/opt/postgresql@16/bin:$PATH"
# 直连 GitHub Pages / docs.idempiere.org 会在 1–2 MB 后停住。
# FlClash 监听 127.0.0.1:7890。环境里若残留已关闭的 63981 代理，必须覆盖掉。
# 阿里云、华为云 Maven 继续直连，避免国内镜像再绕一跳。
export http_proxy="http://127.0.0.1:7890"
export https_proxy="http://127.0.0.1:7890"
export HTTP_PROXY="http://127.0.0.1:7890"
export HTTPS_PROXY="http://127.0.0.1:7890"
export ALL_PROXY="http://127.0.0.1:7890"
export no_proxy="localhost,127.0.0.1,maven.aliyun.com,repo.huaweicloud.com"
export NO_PROXY="$no_proxy"
export MAVEN_OPTS="-Xmx3g -Djava.net.preferIPv4Stack=true -Dmaven.wagon.http.retryHandler.count=5 -Daether.connector.connectTimeout=60000 -Daether.connector.requestTimeout=180000 -Dhttp.proxyHost=127.0.0.1 -Dhttp.proxyPort=7890 -Dhttps.proxyHost=127.0.0.1 -Dhttps.proxyPort=7890 -Dhttp.nonProxyHosts=localhost|127.0.0.1|maven.aliyun.com|repo.huaweicloud.com"
cd "$ROOT/idempiere"
MVN="$ROOT/runtime/apache-maven-3.9.6/bin/mvn"
SETTINGS="$ROOT/runtime/settings-build.xml"
PROXY_PORT=18081
PROXY_PID=""
if ! curl -sf --max-time 1 "http://127.0.0.1:${PROXY_PORT}/health" >/dev/null; then
  python3 "$ROOT/runtime/maven-curl-proxy.py" "$PROXY_PORT" >>"$ROOT/runtime/maven-curl-proxy.log" 2>&1 &
  PROXY_PID=$!
fi
cleanup() { if [ -n "$PROXY_PID" ]; then kill "$PROXY_PID" 2>/dev/null || true; fi; }
trap cleanup EXIT
ready=0
for _ in 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16 17 18 19 20; do
  if curl -sf --max-time 1 "http://127.0.0.1:${PROXY_PORT}/health" >/dev/null; then
    ready=1
    break
  fi
  sleep 0.2
done
if [ "$ready" -ne 1 ]; then
  echo "maven curl proxy failed to start"
  exit 1
fi
rm -rf "$HOME/.m2/repository/org/apache/groovy/groovy-console/sources"
RESUME="${1:-}"
for attempt in 1 2 3 4 5 6 7 8; do
  echo "===== ATTEMPT $attempt ${RESUME} ====="
  LOG="$ROOT/runtime/maven-attempt.log"
  # RESUME 形如 -rf :模块名。上一轮已经成功的模块不再重编。
  "$MVN" -s "$SETTINGS" verify -DskipTests $RESUME >"$LOG" 2>&1
  code=$?
  tail -n 30 "$LOG"
  if [ "$code" -eq 0 ]; then
    echo BUILD_OK
    exit 0
  fi
  echo "===== ATTEMPT $attempt FAILED code=$code，尝试补构件 ====="
  python3 "$ROOT/runtime/fill-maven-miss.py" "$LOG"
  fill=$?
  next=$(sed -n 's/.*mvn <args> \(-rf :[^ ]*\).*/\1/p' "$LOG" | tail -n 1)
  if [ -n "$next" ]; then
    RESUME="$next"
    echo "RESUME $RESUME"
  fi
  if [ "$fill" -ne 0 ]; then
    echo "NO_RECOVERY fill=$fill"
    exit "$code"
  fi
done
echo "NO_RECOVERY attempts exhausted"
exit 1
