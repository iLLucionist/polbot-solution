// Log Analytics workspace. Generic.

@description('Name of the workspace.')
param name string

@description('Azure region of the workspace.')
param location string

@description('Days the workspace keeps logs.')
param retentionInDays int

// The workspace, paid per GB.
resource workspace 'Microsoft.OperationalInsights/workspaces@2026-03-01' = {
  name: name
  location: location
  properties: {
    sku: { name: 'PerGB2018' }
    retentionInDays: retentionInDays
  }
}
