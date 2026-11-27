// Azure Bot registration of a single-tenant app, with its Teams channel: global,
// free tier. Generic.

@description('Name of the bot resource.')
param name string

@description('Name of the bot as Azure shows it.')
param displayName string

@description('Client ID of the app registration the bot signs in with.')
param appId string

@description('Entra tenant of that app registration.')
param tenantId string

@description('Address the Bot Connector posts messages to, such as https://host/api/messages.')
param endpoint string

// The registration: tells the Bot Connector where messages for this app go.
// publicNetworkAccess is written out: what-if expects Enabled where it is left out,
// while Azure stores nothing, so the difference would stay on every what-if.
resource bot 'Microsoft.BotService/botServices@2022-09-15' = {
  name: name
  location: 'global'
  kind: 'azurebot'
  sku: { name: 'F0' }
  properties: {
    displayName: displayName
    endpoint: endpoint
    msaAppId: appId
    msaAppType: 'SingleTenant'
    msaAppTenantId: tenantId
    publicNetworkAccess: 'Enabled'
  }
}

// The Teams channel; Azure adds the web chat and Direct Line channels to every bot itself.
// deploymentEnvironment is written out with the value Azure gives a new channel in the
// public cloud: left out, what-if predicts a change to FallbackDeploymentEnvironment.
resource teamsChannel 'Microsoft.BotService/botServices/channels@2022-09-15' = {
  parent: bot
  name: 'MsTeamsChannel'
  location: 'global'
  properties: {
    channelName: 'MsTeamsChannel'
    properties: { isEnabled: true, deploymentEnvironment: 'CommercialDeployment' }
  }
}
