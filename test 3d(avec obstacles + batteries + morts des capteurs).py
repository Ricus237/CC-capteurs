import numpy as np
import matplotlib.pyplot as plt
import matplotlib.animation as animation
from mpl_toolkits.mplot3d import Axes3D
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
import random

# --- CONFIGURATION ---
LIMITES = 100
VITESSE_BOTS = 6.0
MUR_X_MIN, MUR_X_MAX = -30, 30
MUR_Y_POS = 40  # Le mur est placé à Y = 40
MUR_Z_HAUTEUR = 60

class Node:
    def __init__(self, is_user=False):
        self.is_user = is_user
        self.dead = False
        
        # Position initiale
        self.x = random.uniform(-LIMITES, LIMITES)
        self.y = random.uniform(-LIMITES, 0) if is_user else random.uniform(-LIMITES, LIMITES)
        self.z = random.uniform(10, 90) if not is_user else 0
        
        # Batterie
        self.batterie = 100.0
        
        # Mouvement
        self.vx = random.choice([-1, 1]) * VITESSE_BOTS
        self.vy = random.choice([-1, 1]) * VITESSE_BOTS
        self.vz = random.choice([-0.5, 0.5]) * VITESSE_BOTS
        self.type_mouv = random.choice(["LINEAIRE", "CHAOS"])

        # État Réseau
        self.is_transmitting = False
        self.mode = "VEILLE"
        self.couleur = "gray"
        self.timer = random.randint(0, 50)

    def check_obstacle(self):
        """Vérifie si la ligne de vue vers la base (0,0,80) est coupée par le mur"""
        # Simplification géométrique : Si le nœud est derrière le mur (Y > 40) 
        # et dans la largeur du mur (-30 < X < 30), le signal est bloqué.
        blocked = False
        if self.y > MUR_Y_POS and (MUR_X_MIN < self.x < MUR_X_MAX) and self.z < MUR_Z_HAUTEUR:
            blocked = True
        return blocked

    def update_physique(self, souris_x, souris_y):
        if self.dead: 
            self.z = 0 # Tombe au sol
            return

        # 1. Mouvement
        if self.is_user:
            self.x, self.y = souris_x, souris_y
        else:
            if self.type_mouv == "LINEAIRE":
                self.x += self.vx; self.y += self.vy; self.z += self.vz
                # Rebonds
                if not (-LIMITES < self.x < LIMITES): self.vx *= -1
                if not (-LIMITES < self.y < LIMITES): self.vy *= -1
                if not (0 < self.z < 100): self.vz *= -1
            else: # Chaos
                self.x += random.uniform(-VITESSE_BOTS, VITESSE_BOTS)
                self.y += random.uniform(-VITESSE_BOTS, VITESSE_BOTS)
                self.z += random.uniform(-VITESSE_BOTS, VITESSE_BOTS)
                self.x = np.clip(self.x, -LIMITES, LIMITES)
                self.y = np.clip(self.y, -LIMITES, LIMITES)
                self.z = np.clip(self.z, 0, 100)

        # 2. Gestion Batterie
        if self.is_transmitting:
            conso = 0.2 if "HAUT DÉBIT" in self.mode else 0.8 # Boost consomme plus
            self.batterie -= conso
        else:
            self.batterie -= 0.01 # Veille

        if self.batterie <= 0:
            self.batterie = 0
            self.dead = True
            self.is_transmitting = False

    def update_ia(self):
        if self.dead: return 0, -999

        # Gestion cycle transmission (Bots)
        if not self.is_user:
            self.timer += 1
            if self.timer > 50:
                self.is_transmitting = not self.is_transmitting
                self.timer = 0

        # Physique Signal
        dist = np.sqrt(self.x**2 + self.y**2 + self.z**2)
        obstacle = self.check_obstacle()
        
        if obstacle:
            rssi = -120 # Signal mort (bloqué)
        else:
            rssi = -40 - (20 * np.log10(dist if dist > 1 else 1))

        # IA Cognitive
        if not self.is_transmitting:
            self.mode = "VEILLE"
            self.couleur = "gray"
        else:
            if obstacle:
                self.mode = "BLOCAGE (MUR)"
                self.couleur = "black" # Pas de lien
            elif rssi > -65:
                self.mode = "HAUT DÉBIT"
                self.couleur = "lime"
            elif rssi > -85:
                self.mode = "MOYEN"
                self.couleur = "orange"
            else:
                self.mode = "BOOST PUISSANCE"
                self.couleur = "red"

        return dist, rssi

class SimPro3D:
    def __init__(self, nb_bots=15):
        self.fig = plt.figure(figsize=(14, 9), facecolor='black')
        self.ax = self.fig.add_subplot(111, projection='3d')
        self.ax.set_facecolor('#101010') # Gris très foncé
        self.ax.axis('off')
        
        self.nodes = [Node(is_user=True)] + [Node() for _ in range(nb_bots)]
        self.souris_x, self.souris_y = 0, -50

        # Events
        self.fig.canvas.mpl_connect('motion_notify_event', self.on_move)
        self.fig.canvas.mpl_connect('key_press_event', self.on_key)
        self.fig.canvas.mpl_connect('key_release_event', self.on_key_rel)
        
        self.info = self.fig.text(0.02, 0.9, "", color='white', fontfamily='monospace', fontsize=11)

    def on_move(self, event):
        if event.xdata: self.souris_x, self.souris_y = event.xdata, event.ydata

    def on_key(self, event):
        if event.key == ' ': self.nodes[0].is_transmitting = True

    def on_key_rel(self, event):
        if event.key == ' ': self.nodes[0].is_transmitting = False

    def draw_wall(self):
        # Dessin du mur (Obstacle)
        # Sommets du rectangle 3D
        verts = [
            [(MUR_X_MIN, MUR_Y_POS, 0), (MUR_X_MAX, MUR_Y_POS, 0), 
             (MUR_X_MAX, MUR_Y_POS, MUR_Z_HAUTEUR), (MUR_X_MIN, MUR_Y_POS, MUR_Z_HAUTEUR)]
        ]
        poly = Poly3DCollection(verts, alpha=0.4, facecolors='red', edgecolors='white')
        self.ax.add_collection3d(poly)
        # Texte sur le mur
        self.ax.text(0, MUR_Y_POS, MUR_Z_HAUTEUR+5, "OBSTACLE (BÉTON)", color='red', ha='center')

    def update(self, frame):
        self.ax.clear()
        self.ax.set_xlim(-LIMITES, LIMITES); self.ax.set_ylim(-LIMITES, LIMITES); self.ax.set_zlim(0, 100)
        self.ax.axis('off')

        # Dessins fixes
        self.draw_wall()
        self.ax.scatter([0], [0], [80], color='white', s=150, marker='^') # Base
        self.ax.plot([0,0], [0,0], [0,80], color='white', alpha=0.3)
        
        # Sol grille
        xx, yy = np.meshgrid(range(-LIMITES, LIMITES, 20), range(-LIMITES, LIMITES, 20))
        self.ax.plot_wireframe(xx, yy, np.zeros_like(xx), color='cyan', alpha=0.05)

        user = self.nodes[0]
        
        for node in self.nodes:
            node.update_physique(self.souris_x, self.souris_y)
            dist, rssi = node.update_ia()
            
            # VISUELS
            if node.dead:
                self.ax.scatter([node.x], [node.y], [0], color='black', marker='x', s=50)
                continue
            
            # Forme et Taille
            marker = 'D' if node.is_user else 'o'
            size = 150 if node.is_user else (50 * (node.batterie/100)) # Taille réduit avec batterie
            
            self.ax.scatter([node.x], [node.y], [node.z], 
                           color=node.couleur, s=size, marker=marker, edgecolors='white')

            # Lien Radio
            if node.is_transmitting and node.couleur != 'black':
                # Ligne pointillée si batterie faible
                style = ':' if node.batterie < 30 else '-'
                width = 2 if node.is_user else 1
                self.ax.plot([0, node.x], [0, node.y], [80, node.z], 
                             color=node.couleur, linestyle=style, linewidth=width)

        # Info Panel
        etat_user = "MORT (Batterie vide)" if user.dead else user.mode
        txt = (f"--- VOTRE CAPTEUR (USER) ---\n"
               f"Batterie : {user.batterie:.1f} %\n"
               f"État IA  : {etat_user}\n"
               f"Signal   : {user.update_ia()[1]:.0f} dBm\n"
               f"\n--- LÉGENDE ---\n"
               f"Vert   : Haut Débit (Éco)\n"
               f"Rouge  : Boost (Gourmand)\n"
               f"Noir   : Mort / Bloqué\n"
               f"Mur Rouge : Coupe le signal")
        self.info.set_text(txt)

# Lancement
sim = SimPro3D(nb_bots=10) # 10 bots pour bien voir l'effet de foule
ani = animation.FuncAnimation(sim.fig, sim.update, frames=200, interval=40, blit=False)
plt.show()