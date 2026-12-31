# Demonstração no GitHub Pages

## Objetivo

Quem abre o repositório vê o site montado, com dados fictícios, sem instalar nada. Serve para mostrar o design e a ideia do projeto.

## Entra

- Um link no topo do README, que abre direto no mês, sem login.
- Uma faixa com "Demonstração com dados fictícios" e o link do repositório.
- O ano de 2026 de uma pessoa inventada, com todas as abas preenchidas.
- Data parada em 15 de outubro de 2026, para a demonstração nunca parecer vazia ou atrasada.
- Publicação automática a cada mudança na `main`.

## Não entra

- Salvar. Os formulários abrem, mas qualquer mudança mostra "Na demonstração, nada é salvo."
- Outros anos, login e o bot do Telegram.

## Regras

- Os dados vêm de um exemplo escrito para isso (`tools/demo_data.py`), nunca do banco de uso. O gerador cria um banco temporário e o apaga no fim.
- Os totais são calculados pelo servidor real. O site não refaz nenhuma conta.
- O site normal continua igual: o modo de demonstração só existe na compilação própria.

## Abordagens

- **Respostas gravadas (escolhida):** a API real responde a partir dos dados fictícios, e as respostas viram um arquivo publicado com o site. Simples e fiel, mas sem edição.
- **Cálculos em JavaScript:** permitiria editar, mas repetiria as regras de `app/domain/`, o que o projeto proíbe.
- **Python no navegador:** permitiria editar sem repetir regras, mas o carregamento é lento e o banco teria de ser substituído.

## Decisões técnicas

- Rotas depois de `#` e caminhos relativos: o GitHub Pages não tem servidor para redirecionar as rotas, e assim o endereço da publicação não importa.
- O workflow de publicação é separado do CI, e só o job de publicação tem permissão de escrita no Pages.
