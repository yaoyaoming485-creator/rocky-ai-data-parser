# UI Automation 控件树导出(V3.2 只读探测)
#
# 用 Windows 自带的 UIAutomationClient 程序集遍历窗口控件树,
# 把 Name / AutomationId / ControlType / Value / Text 等属性导出成 JSON。
#
# 参数:
#   -Handle       目标窗口句柄(十进制); 0 表示只枚举顶层窗口
#   -TitleFilter  按标题模糊匹配的顶层窗口名; 为空则用 -Handle
#   -MaxElements  最多导出多少个控件(默认 400)
#   -OutFile      输出 JSON 文件路径(UTF-8)
#
# 本脚本只读取窗口公开暴露的自动化属性, 不做任何写操作。

param(
  [int]$Handle = 0,
  [string]$TitleFilter = "",
  [int]$MaxElements = 400,
  [string]$OutFile = ""
)

$ErrorActionPreference = "Stop"
Add-Type -AssemblyName UIAutomationClient
Add-Type -AssemblyName UIAutomationTypes

function Get-ElementInfo($el) {
  $info = [ordered]@{
    name = ""; automation_id = ""; control_type = ""; value = ""; text = "";
    class_name = ""; process_id = 0; offscreen = $true; rect = ""; enabled = $true
  }
  try { $info.name = [string]$el.Current.Name } catch {}
  try { $info.automation_id = [string]$el.Current.AutomationId } catch {}
  try { $info.control_type = [string]$el.Current.ControlType.ProgrammaticName } catch {}
  try { $info.class_name = [string]$el.Current.ClassName } catch {}
  try { $info.process_id = [int]$el.Current.ProcessId } catch {}
  try { $info.offscreen = [bool]$el.Current.IsOffscreen } catch {}
  try { $info.enabled = [bool]$el.Current.IsEnabled } catch {}
  try {
    $r = $el.Current.BoundingRectangle
    $info.rect = ("{0},{1},{2},{3}" -f $r.X, $r.Y, $r.Width, $r.Height)
  } catch {}
  try {
    $vp = $el.GetCurrentPattern([System.Windows.Automation.ValuePattern]::Pattern)
    if ($vp) { $info.value = [string]$vp.Current.Value }
  } catch {}
  try {
    $tp = $el.GetCurrentPattern([System.Windows.Automation.TextPattern]::Pattern)
    if ($tp) { $info.text = [string]$tp.DocumentRange.GetText(-1) }
  } catch {}
  return $info
}

function Export-Tree($root) {
  $list = New-Object System.Collections.ArrayList
  $walker = [System.Windows.Automation.TreeWalker]::ControlViewWalker
  $queue = New-Object System.Collections.Queue
  $queue.Enqueue(@{ el = $root; depth = 0 })
  while ($queue.Count -gt 0 -and $list.Count -lt $MaxElements) {
    $node = $queue.Dequeue()
    $el = $node.el
    $depth = $node.depth
    [void]$list.Add((Get-ElementInfo $el))
    if ($depth -ge 12) { continue }
    try {
      $child = $walker.GetFirstChild($el)
      while ($child) {
        $queue.Enqueue(@{ el = $child; depth = $depth + 1 })
        $child = $walker.GetNextSibling($child)
        if ($list.Count -ge $MaxElements) { break }
      }
    } catch {}
  }
  return $list
}

$result = [ordered]@{
  ok = $false
  error = ""
  generated_at = (Get-Date).ToString("s")
  windows = @()
  elements = @()
  element_count = 0
}

try {
  $root = [System.Windows.Automation.AutomationElement]::RootElement
  $targets = @()
  if ($Handle -ne 0) {
    $el = [System.Windows.Automation.AutomationElement]::FromHandle([IntPtr]$Handle)
    if ($el) { $targets += $el }
  }
  if ($TitleFilter -ne "") {
    $cond = New-Object System.Windows.Automation.PropertyCondition(
      [System.Windows.Automation.AutomationElement]::ControlTypeProperty,
      [System.Windows.Automation.ControlType]::Window)
    foreach ($w in $root.FindAll([System.Windows.Automation.TreeScope]::Children, $cond)) {
      if ($w.Current.Name -like "*$TitleFilter*") { $targets += $w }
    }
  }
  $all = New-Object System.Collections.ArrayList
  foreach ($t in $targets) {
    $info = Get-ElementInfo $t
    $info["depth"] = 0
    [void]$all.Add($info)
    foreach ($e in (Export-Tree $t)) { [void]$all.Add($e) }
  }
  $result.elements = $all
  $result.element_count = $all.Count
  $result.windows = @($targets | ForEach-Object { Get-ElementInfo $_ })
  $result.ok = $true
} catch {
  $result.error = $_.Exception.Message
}

if ($OutFile -ne "") {
  $json = $result | ConvertTo-Json -Depth 6
  [System.IO.File]::WriteAllText($OutFile, $json, (New-Object System.Text.UTF8Encoding($false)))
} else {
  $result | ConvertTo-Json -Depth 6
}
