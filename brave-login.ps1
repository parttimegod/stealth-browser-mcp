<#
Opens the MCP's Brave window on screen so you can sign in to sites once; the MCP reuses those sessions.
  .\brave-login.ps1                                  # empty window
  .\brave-login.ps1 youtube.com github.com          # open these sites in tabs
Close the window when you are done. Same settings as the registered MCP server.
#>
$env:SBM_CHANNEL = 'brave'
$env:SBM_PROFILE_DIR = "$env:LOCALAPPDATA\stealth-browser-mcp\brave-profile"
& "$PSScriptRoot\.venv\Scripts\python.exe" -m stealth_browser_mcp.login @args
