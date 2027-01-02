# UI Automation 读取管道自检(V3.2)
#
# 造一个带战局字样的测试窗口, 用与正式探测完全相同的导出脚本读取它,
# 证明"UIA 控件树 -> JSON"这条管道在本机确实可用。
#
# 参数: -OutFile 输出 JSON 路径

param([string]$OutFile = "")

$ErrorActionPreference = "Stop"
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing

$dumpScript = Join-Path $PSScriptRoot "uia_dump.ps1"

$form = New-Object System.Windows.Forms.Form
$form.Text = "明曦自检窗口"
$form.Width = 460
$form.Height = 300

function Add-Label($text, $x, $y) {
  $l = New-Object System.Windows.Forms.Label
  $l.Text = $text
  $l.AutoSize = $true
  $l.Location = New-Object System.Drawing.Point($x, $y)
  $form.Controls.Add($l)
  return $l
}

function Add-Field($value, $x, $y, $id) {
  $t = New-Object System.Windows.Forms.TextBox
  $t.Text = $value
  $t.Name = $id
  $t.Location = New-Object System.Drawing.Point($x, $y)
  $t.Width = 160
  $form.Controls.Add($t)
  return $t
}

[void](Add-Label "精灵名称" 20 24)
[void](Add-Field "喵喵" 120 20 "spiritName")
[void](Add-Label "等级" 20 58)
[void](Add-Field "30" 120 54 "level")
[void](Add-Label "当前HP" 20 92)
[void](Add-Field "90/120" 120 88 "hp")
[void](Add-Label "技能PP" 20 126)
[void](Add-Field "3/10" 120 122 "pp")
[void](Add-Label "天气" 20 160)
[void](Add-Field "暴晒天气" 120 156 "weather")
[void](Add-Label "回合" 20 194)
[void](Add-Field "3" 120 190 "round")
[void](Add-Label "异常状态" 20 228)
[void](Add-Field "中毒" 120 224 "status")

$form.Show()
[System.Windows.Forms.Application]::DoEvents()
Start-Sleep -Milliseconds 500

if ($OutFile -ne "") {
  & $dumpScript -Handle $form.Handle.ToInt64() -MaxElements 200 -OutFile $OutFile
} else {
  & $dumpScript -Handle $form.Handle.ToInt64() -MaxElements 200
}

$form.Close()
[System.Windows.Forms.Application]::DoEvents()
