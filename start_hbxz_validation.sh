#!/usr/bin/env bash
set -euo pipefail

# 一键恢复淮北西站模拟数据、实时预警和统计分析的运行环境。

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BACKEND_DIR="${ROOT_DIR}/backend"
LOG_DIR="${BACKEND_DIR}/logs"
PYTHON_BIN="${BACKEND_DIR}/.venv/bin/python"
BACKEND_URL="http://127.0.0.1:8090"
DB_HOST="82.156.158.31"
STATION_NAME="淮北西站"

if [[ ! -x "${PYTHON_BIN}" ]]; then
    echo "错误：未找到后端虚拟环境 ${PYTHON_BIN}"
    exit 1
fi

if ! command -v curl >/dev/null 2>&1; then
    echo "错误：未找到 curl"
    exit 1
fi

if ! command -v setsid >/dev/null 2>&1; then
    echo "错误：未找到 setsid"
    exit 1
fi

mkdir -p "${LOG_DIR}"
cd "${BACKEND_DIR}"

TIMESTAMP="$(date '+%Y%m%d-%H%M%S')"
SIM_LOG=""
BACKEND_LOG=""
SIM_PID_FILE="${LOG_DIR}/hbxz_simulator.pid"
BACKEND_PID_FILE="${LOG_DIR}/hbxz_backend.pid"

backend_ready() {
    curl -fsS --max-time 3 "${BACKEND_URL}/api/ready" >/dev/null 2>&1
}

backend_is_hbxz() {
    local response
    response="$(curl -fsS --max-time 3 "${BACKEND_URL}/api/ready")" || return 1
    [[ "${response}" == *'"stationCode":"HBXZ"'* ]]
}

echo "正在检查淮北西站模拟器..."
if pgrep -f "[t]ools/continuous_simulator.py --station 淮北西站 --periodic-alerts" >/dev/null 2>&1; then
    echo "模拟器已在运行，跳过重复启动。"
else
    SIM_LOG="${LOG_DIR}/continuous_simulator_hbxz_${TIMESTAMP}.log"
    setsid -f env \
        PYTHONUNBUFFERED=1 \
        DB_HOST="${DB_HOST}" \
        ENABLE_THRESHOLD_ALERT=true \
        ENABLE_STUCK_ALERT=true \
        ENABLE_OOR_ALERT=true \
        ENABLE_SENSOR_OFFLINE_ALERT=false \
        ENABLE_DAQ_OFFLINE_ALERT=false \
        "${PYTHON_BIN}" "${BACKEND_DIR}/tools/continuous_simulator.py" \
        --station "${STATION_NAME}" \
        --periodic-alerts \
        --max-sample-rate 1 \
        --max-seconds 0 \
        >>"${SIM_LOG}" 2>&1 </dev/null

    sleep 2
    SIM_PID="$(
        pgrep -n -f \
            "[t]ools/continuous_simulator.py --station 淮北西站 --periodic-alerts" \
            || true
    )"
    if [[ -z "${SIM_PID}" ]]; then
        echo "错误：模拟器启动失败，请检查日志 ${SIM_LOG}"
        tail -n 30 "${SIM_LOG}" || true
        exit 1
    fi
    echo "${SIM_PID}" >"${SIM_PID_FILE}"

    sleep 3
    if ! kill -0 "${SIM_PID}" >/dev/null 2>&1; then
        echo "错误：模拟器启动失败，请检查日志 ${SIM_LOG}"
        tail -n 30 "${SIM_LOG}" || true
        exit 1
    fi
    echo "模拟器已启动，PID=${SIM_PID}，日志=${SIM_LOG}"
fi

echo "正在检查后端预警与统计线程..."
if backend_ready; then
    if ! backend_is_hbxz; then
        echo "错误：8090 端口已有其他站点或配置的后端，请先停止。"
        exit 1
    fi
    echo "后端已在运行且站点为淮北西站，跳过重复启动。"
else
    BACKEND_LOG="${LOG_DIR}/backend_hbxz_${TIMESTAMP}.log"
    setsid -f env \
        PYTHONUNBUFFERED=1 \
        DB_HOST="${DB_HOST}" \
        STATION_NAME="${STATION_NAME}" \
        DETECTION_STUCK_SECONDS=3 \
        DETECTION_ALERT_THRESHOLD_ENABLED=true \
        DETECTION_ALERT_OFFLINE_ENABLED=true \
        DETECTION_ALERT_DAQ_OFFLINE_ENABLED=true \
        DETECTION_ALERT_STUCK_ENABLED=true \
        DETECTION_ALERT_OOR_ENABLED=true \
        "${PYTHON_BIN}" -m uvicorn app.main:app \
        --host 0.0.0.0 \
        --port 8090 \
        >>"${BACKEND_LOG}" 2>&1 </dev/null

    sleep 2
    BACKEND_PID="$(
        pgrep -n -f \
            "[u]vicorn app.main:app --host 0.0.0.0 --port 8090" \
            || true
    )"
    if [[ -z "${BACKEND_PID}" ]]; then
        echo "错误：后端启动失败，请检查日志 ${BACKEND_LOG}"
        tail -n 50 "${BACKEND_LOG}" || true
        exit 1
    fi
    echo "${BACKEND_PID}" >"${BACKEND_PID_FILE}"

    ready=0
    for _ in $(seq 1 60); do
        if backend_ready; then
            ready=1
            break
        fi
        if ! kill -0 "${BACKEND_PID}" >/dev/null 2>&1; then
            break
        fi
        sleep 1
    done

    if [[ "${ready}" != "1" ]]; then
        echo "错误：后端未在 60 秒内就绪，请检查日志 ${BACKEND_LOG}"
        tail -n 50 "${BACKEND_LOG}" || true
        exit 1
    fi
    if ! backend_is_hbxz; then
        echo "错误：后端已启动，但站点不是淮北西站。"
        exit 1
    fi
    echo "后端已启动，PID=${BACKEND_PID}，日志=${BACKEND_LOG}"
fi

echo
echo "恢复完成："
echo "  数据库：${DB_HOST}"
echo "  站点：${STATION_NAME}"
echo "  后端：${BACKEND_URL}/docs"
echo "  健康检查：${BACKEND_URL}/api/ready"
echo "  模拟器日志：${SIM_LOG:-沿用当前运行进程的日志}"
echo "  后端日志：${BACKEND_LOG:-沿用当前运行进程的日志}"
