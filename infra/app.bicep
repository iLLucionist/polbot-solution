// Application of one environment (design §12.4): the Container App with the values
// that differ per environment (design §12.1), and once botClientId is in the config
// the bot credentials and the bot registration with its endpoint.
// Specific: reads config, finds the foundation by name and composes the generic
// modules.

import { resourceName } from 'modules/naming.bicep'

@description('Environment to deploy: a key of environments below, such as sandbox.')
param environment string

@description('Tag of the orchestrator image in the registry.')
param imageTag string

// All environment files in one object, as in foundation.bicep (design §12.1).
var environments = {
  sandbox: loadYamlContent('../config/environments/sandbox.yaml')
}
var config = environments[environment]
var application = loadYamlContent('../config/application.yaml')
var location = config.primaryRegion
var suffix = take(uniqueString(resourceGroup().id), 6)

// The one port of the app: the same in the Dockerfile, the ingress and the probes (design §12.4).
var port = 8000

// A start may take up to 10 tries 10 seconds apart. Without a startup probe the liveness
// probe, at its defaults of 3 failures 10 seconds apart, restarts a start that takes
// longer than about 30 seconds; 10 is the most failures Azure allows.
var startupPeriodSeconds = 10
var startupFailureThreshold = 10

// The bot secret stays in Key Vault under one fixed name; the app gets its address,
// without a version, and never the value (design §4.1, §12.4).
// az.environment(): the parameter environment above hides the function.
var botSecretName = loadYamlContent('../config/naming.yaml').secretNames.botClientSecret
var keyVaultName = resourceName('keyVault', '', environment, location, suffix)
var botSecretUrl = 'https://${keyVaultName}${az.environment().suffixes.keyvaultDns}/secrets/${botSecretName}'

// Before teams app create there is no bot: without CLIENT_ID the SDK refuses every
// message with 401 (design §4.1). With it, the SDK also needs the secret; TENANT_ID
// is set below, for the SDK and the settings object alike.
var hasBot = !empty(config.botClientId)
var botSecrets = [{ name: botSecretName, keyVaultUrl: botSecretUrl }]
var botEnvironmentVariables = [
  { name: 'CLIENT_ID', value: config.botClientId }
  { name: 'CLIENT_SECRET', secretRef: botSecretName }
]

// The name teams app create gave the bot resource (register-bot.ps1 -Name).
var botDisplayName = 'PolBot'

// Foundation resources, found by the names the naming function gives.
resource registry 'Microsoft.ContainerRegistry/registries@2025-11-01' existing = {
  name: resourceName('containerRegistry', '', environment, location, suffix)
}

resource identity 'Microsoft.ManagedIdentity/userAssignedIdentities@2024-11-30' existing = {
  name: resourceName('managedIdentity', 'orchestrator', environment, location, suffix)
}

resource containerAppsEnvironment 'Microsoft.App/managedEnvironments@2026-07-01' existing = {
  name: resourceName('containerAppsEnvironment', '', environment, location, suffix)
}

// Storage, Search and Foundry, for their addresses; Search and Foundry carry the
// region code of their own region (design §12.2).
resource storage 'Microsoft.Storage/storageAccounts@2026-09-01' existing = {
  name: resourceName('storageAccount', '', environment, location, suffix)
}

resource search 'Microsoft.Search/searchServices@2026-11-01' existing = {
  name: resourceName('searchService', '', environment, config.searchRegion, suffix)
}

resource foundry 'Microsoft.CognitiveServices/accounts@2026-09-01' existing = {
  name: resourceName('foundry', '', environment, config.aiRegion, suffix)
}

// The values that differ per environment, under the names of the settings object
// (design §12.1), read as the outputs of foundation.bicep are. A deployment is named
// after its model. The settings object reads a list from the environment as JSON. The
// image tag is the version of code, prompt and application.yaml in the audit (§15.1).
var environmentVariables = [
  { name: 'TENANT_ID', value: config.tenantId }
  { name: 'SEARCH_ENDPOINT', value: search.properties.endpoint }
  { name: 'SEARCH_INDEX_NAME', value: config.searchIndexName }
  { name: 'FOUNDRY_ENDPOINT', value: foundry.properties.endpoints['OpenAI Language Model Instance API'] }
  { name: 'CHAT_DEPLOYMENT_NAME', value: application.chatModel }
  { name: 'EMBEDDING_DEPLOYMENT_NAME', value: application.embeddingModel }
  { name: 'STORAGE_BLOB_ENDPOINT', value: storage.properties.primaryEndpoints.blob }
  { name: 'ORCHESTRATOR_IDENTITY_CLIENT_ID', value: identity.properties.clientId }
  { name: 'ALLOWED_USER_OBJECT_IDS', value: string(config.allowedUserObjectIds) }
  { name: 'IMAGE_TAG', value: imageTag }
]

// A stopping replica finishes its running turns: the time limit of a turn, then the
// final message and the audit line, which come after it (design §6, keuze 10).
var terminationGracePeriodSeconds = application.turnTimeoutSeconds + application.finalMessageTimeoutSeconds + 30

// The orchestrator. M0 runs exactly one replica: de-duplication and the
// per-conversation lock rely on it (design §6, keuze 10).
module containerApp 'modules/container-app.bicep' = {
  name: 'containerApp'
  params: {
    name: resourceName('containerApp', 'api', environment, location, suffix)
    location: location
    environmentId: containerAppsEnvironment.id
    workloadProfileName: 'Consumption'
    identityId: identity.id
    registryServer: registry.properties.loginServer
    image: '${registry.properties.loginServer}/orchestrator:${imageTag}'
    port: port
    livenessPath: '/health/live'
    readinessPath: '/health/ready'
    startupPath: '/health/live'
    startupPeriodSeconds: startupPeriodSeconds
    startupFailureThreshold: startupFailureThreshold
    cpu: config.cpu
    memory: config.memory
    keyVaultSecrets: hasBot ? botSecrets : []
    environmentVariables: concat(environmentVariables, hasBot ? botEnvironmentVariables : [])
    minReplicas: config.minReplicas
    maxReplicas: config.maxReplicas
    terminationGracePeriodSeconds: terminationGracePeriodSeconds
  }
}

// The bot registration that teams app create made, taken over under its own name:
// the client ID, the one exception to naming.yaml (design §4.1). From here on the
// messaging endpoint follows the address of the Container App.
module bot 'modules/bot.bicep' = if (hasBot) {
  name: 'bot'
  params: {
    name: config.botClientId
    displayName: botDisplayName
    appId: config.botClientId
    tenantId: config.tenantId
    endpoint: 'https://${containerApp.outputs.fqdn}/api/messages'
  }
}

@description('Public host name of the Container App.')
output fqdn string = containerApp.outputs.fqdn
