// Application of the sandbox environment, first version (design §12.4, §17 step 0):
// the Container App. Specific: reads config, finds the foundation by name and
// composes the generic module. Unit D adds the bot credentials, unit E the bot resource.

import { resourceName, compactName } from 'modules/naming.bicep'

@description('Tag of the orchestrator image in the registry.')
param imageTag string

@description('CPU cores of the container, as text; C01 moves this to config.')
param cpu string = '0.25'

@description('Memory of the container; C01 moves this to config.')
param memory string = '0.5Gi'

var environment = 'sandbox'
var config = loadYamlContent('../config/environments/sandbox.yaml')
var location = config.primaryRegion
var suffix = take(uniqueString(resourceGroup().id), 6)

// The one port of the app: the same in the Dockerfile, the ingress and the probes (design §12.4).
var port = 8000

// Foundation resources, found by the names the naming functions give.
resource registry 'Microsoft.ContainerRegistry/registries@2025-11-01' existing = {
  name: compactName('containerRegistry', environment, location, suffix)
}

resource identity 'Microsoft.ManagedIdentity/userAssignedIdentities@2024-11-30' existing = {
  name: resourceName('managedIdentity', 'orchestrator', environment, location)
}

resource containerAppsEnvironment 'Microsoft.App/managedEnvironments@2026-07-01' existing = {
  name: resourceName('containerAppsEnvironment', '', environment, location)
}

// The orchestrator, on exactly one replica: de-duplication and the per-conversation
// lock rely on it (design §6, keuze 10).
module containerApp 'modules/container-app.bicep' = {
  name: 'containerApp'
  params: {
    name: resourceName('containerApp', 'api', environment, location)
    location: location
    environmentId: containerAppsEnvironment.id
    workloadProfileName: 'Consumption'
    identityId: identity.id
    registryServer: registry.properties.loginServer
    image: '${registry.properties.loginServer}/orchestrator:${imageTag}'
    port: port
    livenessPath: '/health/live'
    readinessPath: '/health/ready'
    cpu: cpu
    memory: memory
    minReplicas: 1
    maxReplicas: 1
  }
}

@description('Public host name of the Container App.')
output fqdn string = containerApp.outputs.fqdn
