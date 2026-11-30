# 一键启动：构建判题沙箱镜像 + 启动全部服务
#
# 用法：
#   powershell -ExecutionPolicy Bypass -File .\start.ps1
#   powershell -ExecutionPolicy Bypass -File .\start.ps1 -DryRun   # 只打印命令，不执行
#
# 说明：本脚本只调用两条 docker 命令，不做其他改动。

param([switch]$DryRun)

# 不用 Stop：docker 会把构建进度写到 stderr，Stop 模式下容易被当成错误中断
$ErrorActionPreference = "Continue"

$root = $PSScriptRoot
$deploy = Join-Path $root "deploy"

function Run-Step {
    param([string]$Desc, [string]$WorkDir, [string]$Exe, [string[]]$CmdArgs)

    Write-Host ""
    Write-Host ("==> " + $Desc)
    Write-Host ("    " + $Exe + " " + ($CmdArgs -join " "))
    if ($DryRun) { return $true }

    Push-Location $WorkDir
    try {
        & $Exe @CmdArgs
        $code = $LASTEXITCODE
    }
    finally {
        Pop-Location
    }

    if ($code -ne 0) {
        Write-Host ""
        Write-Host ("命令执行失败（退出码 " + $code + "）：" + $Desc)
        Write-Host "可以按 README 的手动步骤逐条执行，定位是哪一步出错。"
        return $false
    }
    return $true
}

if (-not (Test-Path (Join-Path $deploy ".env"))) {
    Write-Host "==> 未找到 deploy/.env，自动从模板复制一份"
    if (-not $DryRun) {
        Copy-Item (Join-Path $deploy ".env.example") (Join-Path $deploy ".env")
    }
}

$ok = Run-Step "构建判题沙箱镜像（首次需几分钟）" $root "docker" @("build", "-f", "core/Dockerfile.judge", "-t", "c-judge:local", "core")
if ($ok) {
    $ok = Run-Step "启动全部服务" $deploy "docker" @("compose", "up", "-d")
}
if ($ok) {
    [void](Run-Step "查看服务状态" $deploy "docker" @("compose", "ps"))
}

Write-Host ""
if ($DryRun) {
    Write-Host "（DryRun：以上命令未实际执行）"
}
elseif ($ok) {
    Write-Host "启动完成。"
    Write-Host "  前端：http://localhost:8501"
    Write-Host "  Dify：http://localhost:8080"
    Write-Host "  判题：http://127.0.0.1:8001/health"
    Write-Host ""
    Write-Host "首次使用还需要在 Dify 里初始化：安装通义插件、导入工作流、建知识库、创建 API 密钥，"
    Write-Host "然后把密钥填进 deploy/.env 的 DIFY_API_KEY，再执行："
    Write-Host "    cd deploy; docker compose up -d streamlit"
}
else {
    Write-Host "启动未完成，请按上面的提示排查。"
    exit 1
}
