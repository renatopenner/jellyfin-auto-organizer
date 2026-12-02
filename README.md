# Jellyfin Auto Organizer

Automação via API REST do Jellyfin para **categorizar**, **corrigir títulos, sinopses e capas (posters)** e **baixar legendas em português** automaticamente para novos filmes e séries.

## Funcionalidades

- **Detecção automática de mídia sem metadados**: identifica filmes e episódios recém-adicionados sem sinopse, sem IDs de provedor (TMDB/TVDB/IMDb) ou com nomes brutos de release (`1080p`, `WEB-DL`, `BluRay`, `UIndex`, etc.).
- **Parser inteligente de nomes**: extrai título limpo, ano e padrão `SxxExx` de nomes de arquivos/pastas de torrent.
- **Metadados e Capas oficiais**:
  - Filmes: vincula aos provedores (TMDB/IMDb/TVDB) e dispara atualização completa de sinopse, gêneros, capas e fundos.
  - Episódios de séries que caíram na biblioteca de Filmes (ex.: pasta `torrents`): identifica a série no TMDB, formata título/ordenação, aplica sinopse, gêneros, trava metadados (`LockData`) e aplica o pôster oficial.
- **Legendas automáticas (Open Subtitles)**: verifica se novos filmes e episódios já possuem faixa de legenda em português (`por`/`pob`/`pt`) e baixa automaticamente via plugin Open Subtitles do Jellyfin.
- **Exclusão automática de propagandas**: detecta e exclui clipes promocionais de torrents (`BLUDV.mp4`, `WOLVERDON*.mp4`, etc.) mantendo os episódios e filmes reais intactos.
- **Categorização em Coleções**: dispara a tarefa `TMDbBoxSetsRefreshLibraryTask` para agrupar franquias automaticamente.
- **Interface Gráfica (Desktop App)**: janela nativa em `tkinter` (`JellyfinAutoOrganizer.bat` ou `python -m jellyfin_organizer --gui`).

## Requisitos

- Python 3.10+ (apenas biblioteca padrão — zero dependências externas)
- Servidor Jellyfin com chave de API de administrador e plugin **Open Subtitles** ativo

## Configuração

1. Copie `.env.example` para `.env` e preencha suas credenciais:
   ```env
   JELLYFIN_URL=http://pennerserver2:8096
   JELLYFIN_API_KEY=sua_chave_api
   JELLYFIN_USER_ID=seu_user_id
   SUBTITLE_LANGUAGES=por,pob
   ```

2. Execute manualmente (ou com `--dry-run` para simular):
   ```bash
   python -m jellyfin_organizer --dry-run
   python -m jellyfin_organizer
   ```

3. (Opcional) Agende execução automática a cada 30 minutos no Windows:
   ```powershell
   .\setup_task.ps1
   ```

## Testes

```bash
python -m unittest discover -s tests -v
```
