// Built-in role definitions and the role assignment type (design §12.3).
// Generic: knows Azure roles, nothing of PolBot. It declares no resources.

@export()
@description('Built-in role definition IDs by role name, as bare GUIDs: role assignment names use them (design §12.2).')
var roleDefinitionIds = {
  AcrPull: '7f951dda-4ed3-4680-a7ca-43fe172d538d'
  'Key Vault Secrets Officer': 'b86a8fe4-44ce-4948-aee5-eccb2c155cd7'
  'Key Vault Secrets User': '4633458b-17de-408a-b874-0445c86b69e6'
}

@export()
@description('One role for one principal, on the scope of the module that receives it.')
type roleAssignment = {
  @description('Object ID of the principal.')
  principalId: string

  @description('Kind of principal.')
  principalType: 'ServicePrincipal' | 'User'

  @description('Bare GUID of the role definition.')
  roleDefinitionId: string
}
