# Ansible — servidor futebol

Configura o VPS `futebol.tenseigan.dev` (Ubuntu 24.04, Contabo).

- `bootstrap.yml` — utilizador `gil`, SSH só com chave, firewall, atualizações automáticas.
- `k3s.yml` — k3s com versão fixa, sem Traefik, regras da firewall para as redes internas.

## Reconstruir o servidor do zero

1. **Painel da Contabo:** reinstalar Ubuntu 24.04 e gerar a senha do root (guardar no gestor de palavras-passe).
2. **Acesso inicial (à mão, no portátil):**
   ```bash
   ssh-keygen -R futebol.tenseigan.dev
   ssh-keygen -R 77.216.164.134
   ssh-copy-id -i ~/.ssh/futebol_contabo.pub -o IdentitiesOnly=yes root@futebol.tenseigan.dev
   ```
3. **Bootstrap** (em `infra/ansible/`):
   ```bash
   ssh-add ~/.ssh/futebol_contabo
   ansible-playbook bootstrap.yml -e ansible_user=root   # única vez como root; fecha o root no fim
   ansible-playbook bootstrap.yml                         # como gil: deve dar changed=0
   ```
4. **k3s:**
   ```bash
   ansible-playbook k3s.yml
   ```
5. **Kubeconfig** (certificados novos a cada instalação):
   ```bash
   ssh futebol 'sudo cat /etc/rancher/k3s/k3s.yaml' > ~/.kube/futebol.yaml
   chmod 600 ~/.kube/futebol.yaml
   ```

## Usar o kubectl a partir do portátil

A porta 6443 está fechada na firewall; o acesso é por túnel SSH.

```bash
# terminal 1
ssh -N -L 6443:127.0.0.1:6443 futebol
# terminal 2
export KUBECONFIG=~/.kube/futebol.yaml
kubectl get nodes
```
