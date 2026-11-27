// Parameters of app.bicep for the sandbox: the environment choice and the image
// tag, which deploy-app.ps1 sets in IMAGE_TAG (design §12.1).
using '../app.bicep'

param environment = 'sandbox'
param imageTag = readEnvironmentVariable('IMAGE_TAG')
