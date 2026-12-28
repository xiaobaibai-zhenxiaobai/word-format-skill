# Private worker for proof.py. Call it only with a trusted local working copy.
param([Parameter(Mandatory=$true)][string]$InputCopy,
      [ValidateSet("pdf","docx")][string]$Format="pdf")
$ErrorActionPreference = "Stop"
$InputCopy = (Resolve-Path -LiteralPath $InputCopy).Path
$dir = [IO.Path]::GetDirectoryName($InputCopy)
if ([IO.Path]::GetFileName($InputCopy) -notin @("source.docx","source.doc")) { throw "Expected a temporary input copy." }
$copy = Join-Path $dir "saved.docx"
$pdf = Join-Path $dir "proof.pdf"
$state = Join-Path $dir "state.json"
foreach ($path in @($copy,$pdf,$state)) {
    if (Test-Path -LiteralPath $path) { throw "Output already exists." }
}

function Set-ProofStage([string]$Name) {
    if (Test-Path -LiteralPath (Join-Path $dir "cancel")) { throw "Proof cancelled." }
    $Name | Set-Content -LiteralPath (Join-Path $dir "step.txt") -Encoding UTF8
}

function Get-WordMetrics($File) {
    $File.Repaginate()
    $hash = [Security.Cryptography.SHA256]::Create()
    try {
        $entries = @(foreach ($toc in $File.TablesOfContents) {
            [Convert]::ToBase64String($hash.ComputeHash([Text.Encoding]::UTF8.GetBytes($toc.Range.Text)))
        })
    } finally { $hash.Dispose() }
    return [ordered]@{
        pages = $File.ComputeStatistics(2)
        sections = $File.Sections.Count
        tables = $File.Tables.Count
        equations = $File.OMaths.Count
        footnotes = $File.Footnotes.Count
        endnotes = $File.Endnotes.Count
        graphics = $File.InlineShapes.Count + $File.Shapes.Count
        toc = $entries
    }
}

function Update-WordLayout($File) {
    for ($storyId = 1; $storyId -le 17; $storyId++) {
        try { $range = $File.StoryRanges.Item($storyId) } catch { continue }
        $count = 0
        while ($null -ne $range) {
            $count++
            if ($count -gt (2*$File.Sections.Count + $File.Shapes.Count + 20)) { throw "Story range limit exceeded" }
            $total = $range.Fields.Count
            for ($i=1; $i -le $total; $i++) {
                $f = $range.Fields.Item($i)
                if ((-not $f.Locked) -and ($f.Code.Text -match '^\s*(REF|PAGEREF|PAGE|SECTIONPAGES|NUMPAGES|STYLEREF|SEQ)\b')) {
                    $null = $f.Update()
                }
            }
            if ($storyId -le 4) { break }
            $range = $range.NextStoryRange
        }
    }
    foreach ($toc in $File.TablesOfContents) { $null = $toc.Update() }
    $File.Repaginate()
    foreach ($toc in $File.TablesOfContents) { $null = $toc.UpdatePageNumbers() }
    return Get-WordMetrics $File
}

function Test-WordFields($File) {
    $errors = 0
    $unresolved = 0
    $locked = 0
    $seen = 0
    for ($storyId = 1; $storyId -le 17; $storyId++) {
        try { $range = $File.StoryRanges.Item($storyId) } catch { continue }
        $count = 0
        while ($null -ne $range) {
            $count++
            if ($count -gt (2*$File.Sections.Count + $File.Shapes.Count + 20)) { throw "Story range limit exceeded" }
            $total = $range.Fields.Count
            for ($i=1; $i -le $total; $i++) {
                $f = $range.Fields.Item($i)
                $seen++
                if ($f.Result.Text -match '错误[!！]|未定义书签|未找到引用源|找不到引用源|Error!\s*(?:Bookmark|Reference|No )') { $errors++ }
                if ($f.Code.Text -match '^\s*(?:REF|PAGEREF)\s+"?([^\s"\\]+)') {
                    if (-not $File.Bookmarks.Exists($Matches[1])) { $unresolved++ }
                }
                if ($f.Locked) { $locked++ }
            }
            if ($storyId -le 4) { break }
            $range = $range.NextStoryRange
        }
    }
    return [ordered]@{errors=$errors; unresolved=$unresolved; locked=$locked; seen=$seen}
}

function Get-WordTableSpans($File, $Measured) {
    $number = 0
    foreach ($item in $File.Tables) {
        if ($item.NestingLevel -gt 1) { continue }
        $number++
        $r = $item.Range.Duplicate
        $r.Collapse(1)
        $first = $r.Information(3)
        $r = $item.Range.Duplicate
        $null = $r.MoveEnd(1,-1)
        $r.Collapse(0)
        $last = $r.Information(3)
        if ($first -lt 1 -or $last -lt $first) { continue }
        $Measured.Add($number)
        if ($checkDelivery) {
            $repeat = $null
            try { $repeat = [bool]$item.Rows.Item(1).HeadingFormat } catch {}
            $tablePages.Add([ordered]@{number=$number;first=$first;last=$last;repeatHeader=$repeat})
        }
        if ($last -gt $first) {
            $splits = @()
            try {
                $current = $first
                foreach ($row in $item.Rows) {
                    $r = $row.Range.Duplicate
                    $r.Collapse(1)
                    $page = $r.Information(3)
                    if ($page -gt $current) {
                        $splits += [int]$row.Index
                        $current = $page
                    }
                }
            } catch { $splits = @() }
            [ordered]@{number=$number; first=$first; last=$last; rows=$splits}
        }
    }
}

Set-ProofStage "startup"
Add-Type -Name ProofWindow -Namespace WordSkill -MemberDefinition @'
[System.Runtime.InteropServices.DllImport("user32.dll")]
public static extern uint GetWindowThreadProcessId(System.IntPtr window, out uint process);
'@
$prior = @(Get-Process -Name WINWORD -ErrorAction SilentlyContinue | ForEach-Object { $_.Id })
$activationStarted = [DateTime]::UtcNow
$word = $null
$doc = $null
$privateInstance = $false
try {
    try {
        $word = New-Object -ComObject Word.Application
    } catch {
        # A delayed COM server can outlive a failed activation. A PID observed
        # in that time window is not proof of ownership. Never quit it here.
        $activationError = $_
        try {
            $candidates = @(Get-Process -Name WINWORD -ErrorAction SilentlyContinue | Where-Object {
                $_.Id -notin $prior -and $_.SessionId -eq [Diagnostics.Process]::GetCurrentProcess().SessionId -and
                $_.StartTime.ToUniversalTime() -ge $activationStarted -and $_.MainWindowHandle -eq 0
            } | ForEach-Object { @{pid=$_.Id;created=$_.StartTime.ToFileTimeUtc()} })
            if ($candidates.Count -gt 0) {
                @{candidates=$candidates} | ConvertTo-Json -Depth 4 |
                    Set-Content -LiteralPath (Join-Path $dir "activation.json") -Encoding UTF8
            }
        } catch { }
        throw $activationError
    }
    if ($word.Visible -or $word.UserControl -or $word.Documents.Count -ne 0) {
        throw "Expected a new, hidden, empty Word instance."
    }
    $privateInstance = $true
    $oldAlerts = $word.DisplayAlerts
    $oldSecurity = $word.AutomationSecurity
    $word.DisplayAlerts = 0
    $word.AutomationSecurity = 3
    # Resolve ownership before opening the input, even if Open later blocks.
    Set-ProofStage "identify"
    $doc = $word.Documents.Add()
    [uint32]$wordId = 0
    $null = [WordSkill.ProofWindow]::GetWindowThreadProcessId([IntPtr]$doc.Windows.Item(1).Hwnd, [ref]$wordId)
    $process = Get-Process -Id $wordId
    if ($wordId -in $prior -or $process.ProcessName -ne "WINWORD") {
        $privateInstance = $false
        throw "Cannot confirm a private Word process."
    }
    @{pid=$wordId; created=$process.StartTime.ToFileTimeUtc()} | ConvertTo-Json |
        Set-Content -LiteralPath (Join-Path $dir "owner.json") -Encoding UTF8
    $doc.Close(0)
    $doc = $null
    # Never change persistent user options, even transiently.
    if ($InputCopy.EndsWith(".doc") -and ($word.Options.UpdateLinksAtOpen -or
        ($Format -eq "pdf" -and $word.Options.UpdateLinksAtPrint))) {
        throw "Cannot preflight binary DOC while automatic link updates are enabled."
    }
    Set-ProofStage "opening"
    $doc = $word.Documents.Open($InputCopy,$false,$false,$false)
    if ($doc.ProtectionType -ne -1 -or $doc.TrackRevisions -or $doc.Revisions.Count -gt 0) {
        throw "Resolve protection and revisions before using Word proof."
    }
    if ($Format -eq "pdf") {
        Set-ProofStage "first-update"
        $first = Update-WordLayout $doc
        Set-ProofStage "second-update"
        $second = Update-WordLayout $doc
    } else {
        $first = Get-WordMetrics $doc
        $second = $first
    }
    Set-ProofStage "save"
    if ($Format -eq "pdf") {
        $doc.Save()
        $copy = $InputCopy
    } else {
        $target = [string]$copy
        $doc.SaveAs2([ref]$target, [ref]([int]16))
    }
    $doc.Close(0)
    $doc = $null
    Set-ProofStage "reopen"
    $doc = $word.Documents.Open($copy,$false,$true,$false)
    $final = Get-WordMetrics $doc
    Set-ProofStage "check-fields"
    $checks = Test-WordFields $doc
    Set-ProofStage "check-tables"
    $measured = New-Object 'System.Collections.Generic.List[int]'
    $checkDelivery = Test-Path -LiteralPath (Join-Path $dir "bindings.json")
    $tablePages = New-Object 'System.Collections.Generic.List[object]'
    $spans = @(Get-WordTableSpans $doc $measured)
    if ($checkDelivery) {
        Set-ProofStage "source-pages"
        $bindings = Get-Content -LiteralPath (Join-Path $dir "bindings.json") -Raw | ConvertFrom-Json
        $positions = @(foreach ($pair in $bindings) {
            $pages = @(foreach ($name in @($pair.anchor,$pair.source)) {
                if ($doc.Bookmarks.Exists($name)) {
                    $bound = $doc.Bookmarks.Item([ref]$name).Range.Duplicate
                    $bound.Collapse(1)
                    [int]$bound.Information(3)
                } else { 0 }
            })
            [ordered]@{paragraph=$pair.paragraph;kind=$pair.kind;objectPage=$pages[0];sourcePage=$pages[1]}
        })
        $tocLines = @(foreach ($t in $doc.TablesOfContents) {
            foreach ($line in ($t.Range.Text -split "[\r\n]+")) {
                if ($line.Trim()) { $line.Trim() }
            }
        })
    }
    $a = $first | ConvertTo-Json -Depth 5 -Compress
    $b = $second | ConvertTo-Json -Depth 5 -Compress
    $c = $final | ConvertTo-Json -Depth 5 -Compress
    Set-ProofStage "export"
    $printRefresh = ($Format -eq "pdf" -and $checks.seen -gt 0 -and $word.Options.UpdateFieldsAtPrint)
    $checks.Remove("seen")
    if ($Format -eq "pdf") { $pdfPath = [string]$pdf; $doc.ExportAsFixedFormat($pdfPath,17) }
    Set-ProofStage "report"
    $data = [ordered]@{
        version=[string]$word.Version
        stable=(($a -ceq $b) -and ($b -ceq $c))
        pages=$final.pages
        fields=$checks
        spans=$spans
        measured=$measured.ToArray()
        printRefresh=$printRefresh
    }
    if ($checkDelivery) {
        $data["tables"] = $tablePages.ToArray()
        $data["tocLines"] = $tocLines
        $data["positions"] = $positions
    }
    $data | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath $state -Encoding UTF8
} catch {
    throw ("Word worker line {0}, {1}" -f $_.InvocationInfo.ScriptLineNumber, $_.Exception.Message)
} finally {
    try {
        if ($null -ne $doc) { $doc.Close(0) }
    } finally {
        try {
            if ($privateInstance -and $null -ne $oldSecurity) { $word.AutomationSecurity = $oldSecurity }
        } finally {
            try {
                if ($privateInstance -and $null -ne $oldAlerts) { $word.DisplayAlerts = $oldAlerts }
            } finally {
                try {
                    if ($privateInstance) {
                        if ($word.Visible -or $word.UserControl -or $word.Documents.Count -ne 0) {
                            throw "Word is no longer private or empty. Automatic quit skipped."
                        }
                        $word.Quit()
                    }
                } finally {
                    if ($null -ne $word) { $null = [Runtime.InteropServices.Marshal]::FinalReleaseComObject($word) }
                }
            }
        }
    }
}
