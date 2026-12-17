---
title: Doppelganger API
emoji: ♟️
colorFrom: blue
colorTo: gray
sdk: docker
app_port: 7860
pinned: false
short_description: Backend of Doppelganger, the chess twin built from your games
---

# Doppelganger API

The Python backend of [Doppelganger](https://github.com/RabbitPlayer/doppelganger): game import, the
Style Report, the twin bot (Maia-2) and the after-game review (Stockfish judges, never picks moves).

The block at the top is for Hugging Face: this folder is what gets sent to the Space, and `Dockerfile`
is the recipe it builds. Run it on your own computer with the steps in the main README.

The live server needs these secrets (set in the Space's settings, never in code):

- `API_KEY`: the backend answers only calls that carry it (the website's server sends it).
- `GAME_SECRET`: signs every game played against a twin (fair play).
