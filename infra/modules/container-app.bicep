// Container App with public ingress, health probes and a user-assigned identity. Generic.

@description('Name of the app; also the name of its one container.')
param name string

@description('Azure region of the app.')
param location string

@description('Resource ID of the Container Apps environment.')
param environmentId string

@description('Workload profile of the environment the app runs on, such as Consumption.')
param workloadProfileName string

@description('Resource ID of the user-assigned identity the app runs as and pulls with.')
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

@description('CPU cores of the container, as text, such as 0.25.')
param cpu string

@description('Memory of the container, such as 0.5Gi.')
param memory string

@description('Minimum number of replicas.')
param minReplicas int

@description('Maximum number of replicas.')
param maxReplicas int

// The app: pulls with the identity, serves HTTPS on a public address.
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
    }
    template: {
      containers: [
        {
          name: name
          image: image
          resources: { cpu: json(cpu), memory: memory }
          probes: [
            { type: 'Liveness', httpGet: { path: livenessPath, port: port } }
            { type: 'Readiness', httpGet: { path: readinessPath, port: port } }
          ]
        }
      ]
      scale: { minReplicas: minReplicas, maxReplicas: maxReplicas }
    }
  }
}

@description('Public host name of the app.')
output fqdn string = app.properties.configuration.ingress.fqdn
