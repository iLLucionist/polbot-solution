// Container App with public ingress, health probes, a user-assigned identity and
// secrets that stay in Key Vault. Generic.

@description('A secret of the app whose value stays in Key Vault.')
type keyVaultSecret = {
  @description('Name of the secret on the app.')
  name: string

  @description('Address of the secret in the vault; without a version the app follows the latest one.')
  keyVaultUrl: string
}

@description('An environment variable of the container: a plain value, or the name of an app secret.')
type environmentVariable = {
  @description('Name of the variable.')
  name: string

  @description('Plain value; left out when secretRef is given.')
  value: string?

  @description('Name of the app secret that holds the value; left out when value is given.')
  secretRef: string?
}

@description('Name of the app; also the name of its one container.')
param name string

@description('Azure region of the app.')
param location string

@description('Resource ID of the Container Apps environment.')
param environmentId string

@description('Workload profile of the environment the app runs on, such as Consumption.')
param workloadProfileName string

@description('Resource ID of the user-assigned identity the app runs as, pulls with and reads Key Vault with.')
param identityId string

@description('Login server of the registry, such as myregistry.azurecr.io.')
param registryServer string

@description('Full image reference, including the tag.')
param image string

@description('The one port the container listens on: ingress and probes use it.')
param port int

@description('Path of the liveness probe.')
param livenessPath string

@description('Path of the readiness probe.')
param readinessPath string

@description('Path of the startup probe; liveness and readiness probes wait until it succeeds.')
param startupPath string

@description('Seconds between two tries of the startup probe.')
@minValue(1)
@maxValue(240)
param startupPeriodSeconds int

@description('Failed tries of the startup probe before the container is restarted; with the period, the time a start may take.')
@minValue(1)
@maxValue(10)
param startupFailureThreshold int

@description('CPU cores of the container, as text, such as 0.25.')
param cpu string

@description('Memory of the container, such as 0.5Gi.')
param memory string

@description('Secrets of the app that reference Key Vault; the identity needs Key Vault Secrets User on the vault.')
param keyVaultSecrets keyVaultSecret[]

@description('Environment variables of the container.')
param environmentVariables environmentVariable[]

@description('Minimum number of replicas.')
param minReplicas int

@description('Maximum number of replicas.')
param maxReplicas int

@description('Seconds a replica gets to finish its work after the stop signal, before it is killed.')
param terminationGracePeriodSeconds int

// The app: pulls and reads its secrets with the identity, serves HTTPS on a public address.
resource app 'Microsoft.App/containerApps@2026-07-01' = {
  name: name
  location: location
  identity: {
    type: 'UserAssigned'
    userAssignedIdentities: { '${identityId}': {} }
  }
  properties: {
    environmentId: environmentId
    workloadProfileName: workloadProfileName
    configuration: {
      ingress: { external: true, targetPort: port, transport: 'auto' }
      registries: [{ server: registryServer, identity: identityId }]
      secrets: [
        for secret in keyVaultSecrets: { name: secret.name, keyVaultUrl: secret.keyVaultUrl, identity: identityId }
      ]
    }
    template: {
      containers: [
        {
          name: name
          image: image
          resources: { cpu: json(cpu), memory: memory }
          env: environmentVariables
          probes: [
            {
              type: 'Startup'
              httpGet: { path: startupPath, port: port }
              periodSeconds: startupPeriodSeconds
              failureThreshold: startupFailureThreshold
            }
            { type: 'Liveness', httpGet: { path: livenessPath, port: port } }
            { type: 'Readiness', httpGet: { path: readinessPath, port: port } }
          ]
        }
      ]
      scale: { minReplicas: minReplicas, maxReplicas: maxReplicas }
      terminationGracePeriodSeconds: terminationGracePeriodSeconds
    }
  }
}

@description('Public host name of the app.')
output fqdn string = app.properties.configuration.ingress.fqdn
