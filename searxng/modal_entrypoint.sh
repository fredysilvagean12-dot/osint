#!/bin/sh
# Entrypoint mínimo para Modal: no arranca nada propio y entrega el control
# al runtime de la plataforma, que ejecuta la función Python.
# (El ENTRYPOINT original de SearXNG ejecuta granian y nunca hace exec "$@".)
exec "$@"
