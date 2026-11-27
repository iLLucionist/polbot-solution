// Naming rules as one exported function (design §12.2). Specific: the one module
// that reads config (config/naming.yaml). It declares no resources: a name must
// be known before the rollout, and a module output is not (BCP120, BCP307).

var naming = loadYamlContent('../../config/naming.yaml')

@export()
@description('Returns the name of a resource in the form its type has in config/naming.yaml, such as ca-polbot-api-poc-neu-01 or crpolbotpocneu01abc123. An empty role is left out; the suffix is used only where the type asks for it.')
func resourceName(resourceType string, role string, environment string, region string, suffix string) string =>
  join(
    filter(
      [
        naming.resourceTypes[resourceType].abbreviation
        naming.workload
        role
        naming.environments[environment]
        naming.regions[region]
        naming.instance
        naming.resourceTypes[resourceType].uniqueSuffix ? suffix : ''
      ],
      part => !empty(part)
    ),
    naming.resourceTypes[resourceType].separated ? naming.separator : ''
  )
