# AI Interview Assistant

```powershell
Set-Location D:\AI-Interview-Assistant
.\scripts\setup-dev.ps1
```

The script creates a private `.env`, initializes the local PostgreSQL cluster, installs isolated dependencies, and applies migrations. Use `-Python` or `-PostgresBin` to select installed tools. Use `-ExternalPostgres` with a configured `.env` to connect to an existing database.
