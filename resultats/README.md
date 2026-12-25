# Resultats

Obre experiments.ipynb i selecciona Run All per executar-ho tot. El notebook té dues parts separades:

- Simulador: executa baix, normal i alt amb les llavors definides a la primera cel·la de configuració. També compara dues franges amb i sense una baixa de crupier.
- Backtracking: executa casos deterministes de plantilla completa, baixa d'un crupier, solapament impossible i límit de descans.

Les llavors només afecten el simulador. El backtracking és determinista amb aquestes entrades; el temps mesurat pot variar segons l'ordinador.

El notebook desa les taules CSV a taules/ i actualitza taules.md. La lògica del simulador i la del backtracking són a simulador.py i backtracking.py, respectivament. Cap dels dos mòduls importa l'altre.

Per obrir el notebook des de l'arrel del repositori:

    jupyter notebook resultats/experiments.ipynb

Requisits: Python 3.10 o posterior, Jupyter Notebook i IPython. No cal pandas.

