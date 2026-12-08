# Export the generated DOCX through an isolated Word instance and update its TOC.
$ErrorActionPreference = 'Stop'
$taskRoot = Split-Path $PSScriptRoot -Parent
$taskWord = New-Object -ComObject Word.Application
$taskWord.Visible = $false
$taskWord.DisplayAlerts = 0
Write-Output 'Opening report'
try {
    $taskDoc = $taskWord.Documents.Open((Join-Path $taskRoot 'documentation\CreditLens_Final_Report.docx'),$false,$false,$false)
    Write-Output 'Updating fields'
    $taskDoc.Fields.Update() | Out-Null
    $taskTocStyle = $taskDoc.Styles.Item('toc 1')
    $taskTocStyle.Font.Name = 'Times New Roman'
    $taskTocStyle.Font.Size = 12
    $taskTocStyle.ParagraphFormat.SpaceAfter = 0
    $taskTocStyle.ParagraphFormat.SpaceBefore = 0
    $taskTocStyle.ParagraphFormat.LineSpacingRule = 1
    $taskDoc.Repaginate()
    foreach ($taskToc in $taskDoc.TablesOfContents) { $taskToc.Update() }
    $taskDoc.Save()
    Write-Output 'Exporting PDF'
    $taskDoc.ExportAsFixedFormat((Join-Path $taskRoot 'documentation\CreditLens_Final_Report.pdf'),17)
    Write-Output "Report pages: $($taskDoc.ComputeStatistics(2))"
} finally {
    if ($taskDoc) { $taskDoc.Close(0) }
    $taskWord.Quit()
}
