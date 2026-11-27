// Container Apps environment that sends its logs to a Log Analytics workspace. Generic.

@description('Name of the environment.')
param name string

@description('Azure region of the environment.')
param location string

@description('Name of an existing Log Analytics workspace in the same resource group.')
param logAnalyticsWorkspaceName string

// The workspace; its shared key is read here and never passed as a parameter or output.
resource workspace 'Microsoft.OperationalInsights/workspaces@2026-03-01' existing = {
  name: logAnalyticsWorkspaceName
}

// The environment, of the workload profiles type (Microsoft's default; Consumption
// only is legacy), with only the Consumption profile: billed per second, no plan fee.
resource environment 'Microsoft.App/managedEnvironments@2026-07-01' = {
  name: name
  location: location
  properties: {
    workloadProfiles: [{ name: 'Consumption', workloadProfileType: 'Consumption' }]
    appLogsConfiguration: {
      destination: 'log-analytics'
      logAnalyticsConfiguration: {
        customerId: workspace.properties.customerId
        sharedKey: workspace.listKeys().primarySharedKey
      }
    }
  }
}
