// User-assigned managed identity. Generic.

@description('Name of the identity.')
param name string

@description('Azure region of the identity.')
param location string

// The identity itself.
resource identity 'Microsoft.ManagedIdentity/userAssignedIdentities@2024-11-30' = {
  name: name
  location: location
}

@description('Object ID of the identity, for role assignments.')
output principalId string = identity.properties.principalId

@description('Client ID of the identity, with which the app asks for its tokens.')
output clientId string = identity.properties.clientId
