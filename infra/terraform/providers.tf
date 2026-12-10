# As credenciais vêm de variáveis de ambiente, carregadas com:
#   source ~/.config/futebol-gitops/secrets.env
# Contabo:    CNTB_OAUTH2_CLIENT_ID, CNTB_OAUTH2_CLIENT_SECRET, CNTB_OAUTH2_USER, CNTB_OAUTH2_PASS
# Cloudflare: CLOUDFLARE_API_TOKEN
provider "contabo" {}

provider "cloudflare" {}
