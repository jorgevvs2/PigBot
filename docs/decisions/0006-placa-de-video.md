# 0006: Servidor e placa de vídeo

- Status: aceita
- Data: 2026-12-31
- Substitui em parte a [0002](0002-llm-hospedagem-dominio-e-site.md) (servidor Alpine), a [0004](0004-modelo-do-llm-e-faturas.md) (LLM sem GPU) e a [0005](0005-mensagens-de-voz.md) (transcrição sem placa de vídeo). Os modelos escolhidos continuam os mesmos.

## Contexto

O sistema não vai mais para um servidor com Alpine Linux. Ele roda em um PC com Windows, Docker Desktop e uma RTX 4060 de 8 GB.

## Decisão

1. O `docker-compose.yml` reserva a placa para os serviços `ollama` e `bot`.
2. O LLM e a transcrição de voz rodam na placa. `WHISPER_DEVICE` define onde a voz é transcrita: `cuda`, padrão no Docker, ou `cpu`, padrão fora dele.
3. A única biblioteca CUDA de que a transcrição precisa, a cuBLAS, entra como dependência do projeto, só no Linux.
4. Depois de 5 minutos sem uso (`IDLE_MINUTES`), os dois modelos saem da memória da placa, e a próxima mensagem os carrega de novo. O bot, o site e o banco continuam no ar, porque quase não usam CPU parados.

## Medições

Feitas em 2026-12-31, no mesmo PC.

| | CPU | Placa de vídeo |
| --- | --- | --- |
| `qwen3.5:4b`, 57 mensagens inventadas | 53 certas | 54 certas |
| Tempo mediano por mensagem | 3,2 s | 0,9 s |
| Pior tempo por mensagem | 35,3 s | 8,6 s |
| `large-v3-turbo`, tempo mediano por áudio | 4,2 s | 0,3 s |

- O tempo do LLM em CPU é aproximado, porque outros programas rodavam ao mesmo tempo.
- Os áudios não são os mesmos: em CPU, gravações reais (0005); na placa, seis frases com voz sintética, todas certas. Falta repetir com gravações reais.
- Com os dois modelos carregados, a placa usava cerca de 6 GB de 8 GB, já contado o que o Windows ocupa.

## Consequências

- Sobram cerca de 2 GB na placa. Se outro programa, como um jogo, ocupar esse espaço, o LLM pode ficar mais lento e a transcrição pode falhar.
- A primeira mensagem depois de recriar o contêiner do Ollama levou cerca de 53 s. Recarregá-lo depois do descanso levou de 3 a 5 s.
- Um áudio depois do descanso levou cerca de 4 s para ser transcrito, já com a recarga do modelo de voz.
- A imagem Docker, compartilhada pelo site e pelo bot, passou de 858 MB para 2,62 GB.
- Sem uma placa NVIDIA, `bot` e `ollama` não iniciam com o `docker-compose.yml` atual. O README explica como voltar para a CPU.
