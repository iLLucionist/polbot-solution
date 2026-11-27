// Built-in role definitions, the role assignment types and the conversion of the rows
// of an assignments file into role assignments (design §12.3).
// Generic: knows Azure roles and the columns of the file, nothing of PolBot. It
// declares no resources.

// Every role of config/rbac/assignments.csv is here, also one that no module grants
// yet: deploy-foundation.ps1 reads this table to check the CSV (design §12.3).
@export()
@description('Built-in role definition IDs by role name, as bare GUIDs: role assignment names use them (design §12.2).')
var roleDefinitionIds = {
  AcrPull: '7f951dda-4ed3-4680-a7ca-43fe172d538d'
  'Cognitive Services OpenAI User': '5e0bd9bd-7b93-4f28-af87-19fc36ad61bd'
  'Key Vault Secrets Officer': 'b86a8fe4-44ce-4948-aee5-eccb2c155cd7'
  'Key Vault Secrets User': '4633458b-17de-408a-b874-0445c86b69e6'
  'Search Index Data Contributor': '8ebe5a00-799e-43f5-93ac-243d3dce84a7'
  'Search Index Data Reader': '1407120a-92aa-4202-b7e9-c0e197c71c8f'
  'Search Service Contributor': '7ca78c08-252a-4471-8644-bb5ff32d4ba0'
  'Storage Blob Data Contributor': 'ba92f5b4-2d11-453d-a403-e96b0029c9fe'
  'Storage Blob Data Reader': '2a2b9908-6ea1-4ae2-8e65-a410df84e7d1'
  'Storage Blob Delegator': 'db58b8e5-c6ad-4a2a-8342-4190687cbf4a'
}

@export()
@description('One role for one principal, on the scope of the module that receives it.')
type roleAssignment = {
  @description('Object ID of the principal.')
  principalId: string

  @description('Kind of principal.')
  principalType: principalType

  @description('Bare GUID of the role definition.')
  roleDefinitionId: string
}

@export()
@description('Kind of principal a role is assigned to.')
type principalType = 'ServicePrincipal' | 'User'

@export()
@description('A principal that a principalKey of the assignments file resolves to.')
type principal = {
  @description('Object ID of the principal.')
  principalId: string

  @description('Kind of principal.')
  principalType: principalType
}

@export()
@description('The principals of an assignments file by principalKey.')
type principalMap = {
  @description('The principal a key resolves to.')
  *: principal
}

@export()
@description('One row of the assignments file, as deploy-foundation.ps1 writes it for one environment.')
type assignmentRow = {
  @description('Key of the principal, such as orchestrator-mi.')
  principalKey: string

  @description('Key of the scope, such as search.')
  scopeKey: string

  @description('Name of the role: a key of roleDefinitionIds.')
  roleDefinition: string
}

// A module grants the roles on its own scope; this picks its rows and resolves them
// (design §12.3). deploy-foundation.ps1 has checked every key before Bicep runs.
@export()
@description('Returns the role assignments of the rows for one scope key, each principal key resolved through principals.')
func roleAssignmentsFor(rows assignmentRow[], scopeKey string, principals principalMap) roleAssignment[] =>
  map(filter(rows, row => row.scopeKey == scopeKey), row => {
    principalId: principals[row.principalKey].principalId
    principalType: principals[row.principalKey].principalType
    roleDefinitionId: roleDefinitionIds[row.roleDefinition]
  })
