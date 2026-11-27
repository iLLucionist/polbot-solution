// Naming rules as exported functions (design §12.2). Specific: the one module
// that reads config (config/naming.yaml). It declares no resources: a name must
// be known before the rollout, and a module output is not (BCP120, BCP307).

var naming = loadYamlContent('../../config/naming.yaml')

@export()
@description('Returns a name with separators, such as ca-polbot-api-poc-weu-01; an empty role is left out.')
func resourceName(resourceType string, role string, environment string, region string) string =>
  join(
    filter(
      [
        naming.resourceTypes[resourceType]
        naming.workload
        role
        naming.environments[environment]
        naming.regions[region]
        naming.instance
      ],
      part => !empty(part)
    ),
    naming.separator
  )

@export()
@description('Returns a name of letters and digits only, ending in the suffix that makes it globally unique, such as crpolbotpocweu01abc123.')
func compactName(resourceType string, environment string, region string, suffix string) string =>
  '${naming.resourceTypes[resourceType]}${naming.workload}${naming.environments[environment]}${naming.regions[region]}${naming.instance}${suffix}'
