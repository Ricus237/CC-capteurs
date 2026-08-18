import numpy as np
import matplotlib.pyplot as plt
import matplotlib.animation as animation
from mpl_toolkits.mplot3d import Axes3D
import random

# --- CONFIGURATION ---
LIMITES = 100        # Taille de la zone
VITESSE_BOTS = 8.0   # Facteur de vitesse (x10 par rapport à avant)

class Node:
    def __init__(self, is_user=False, id_node=0):
        self.is_user = is_user
        self.id = id_node
        
        # Position initiale
        self.x = random.uniform(-LIMITES, LIMITES)
        self.y = random.uniform(-LIMITES, LIMITES)
        self.z = random.uniform(10, 90) if not is_user else 0
        
        # Comportement de mouvement
        if is_user:
            self.type_mouvement = "USER"
        else:
            # 50% de chance d'être linéaire, 50% erratique
            self.type_mouvement = random.choice(["LINEAIRE", "ALEATOIRE"])
            
        # Vecteur de vitesse (Pour le mouvement linéaire)
        # On leur donne une direction aléatoire mais constante
        self.vx = random.choice([-1, 1]) * VITESSE_BOTS
        self.vy = random.choice([-1, 1]) * VITESSE_BOTS
        self.vz = random.choice([-0.5, 0.5]) * VITESSE_BOTS

        # État Réseau
        self.is_transmitting = False
        self.mode = "VEILLE"
        self.couleur = "gray"
        self.rayon = 5
        self.timer_cycle = random.randint(0, 50)

    def deplacer(self, souris_x=0, souris_y=0):
        """Gère le déplacement selon le type de bot"""
        
        if self.is_user:
            # Le User suit la souris (restreint aux limites)
            self.x = np.clip(souris_x, -LIMITES, LIMITES)
            self.y = np.clip(souris_y, -LIMITES, LIMITES)
            self.z = 0 # Reste au sol
            
        elif self.type_mouvement == "LINEAIRE":
            # Mouvement fluide en ligne droite avec rebond
            self.x += self.vx
            self.y += self.vy
            self.z += self.vz
            
            # Rebond sur les murs (X)
            if self.x > LIMITES or self.x < -LIMITES:
                self.vx *= -1 # Inverse la direction
            # Rebond sur les murs (Y)
            if self.y > LIMITES or self.y < -LIMITES:
                self.vy *= -1
            # Rebond sur le sol/plafond (Z)
            if self.z > 100 or self.z < 0:
                self.vz *= -1

        elif self.type_mouvement == "ALEATOIRE":
            # Mouvement chaos total (Brownien rapide)
            self.x += random.uniform(-VITESSE_BOTS*1.5, VITESSE_BOTS*1.5)
            self.y += random.uniform(-VITESSE_BOTS*1.5, VITESSE_BOTS*1.5)
            self.z += random.uniform(-VITESSE_BOTS, VITESSE_BOTS)
            
            # On les force à rester dans la boîte s'ils sortent
            self.x = np.clip(self.x, -LIMITES, LIMITES)
            self.y = np.clip(self.y, -LIMITES, LIMITES)
            self.z = np.clip(self.z, 0, 100)

    def logique_ia(self):
        # 1. Simulation Physique
        dist = np.sqrt(self.x**2 + self.y**2 + self.z**2)
        rssi = -40 - (20 * np.log10(dist if dist > 1 else 1))
        
        # 2. Gestion Autonome des transmissions (Bots)
        if not self.is_user:
            self.timer_cycle += 1
            # Les bots transmettent par intermittence (Cycle aléatoire)
            if self.timer_cycle > 40: # Change d'état
                self.is_transmitting = not self.is_transmitting
                self.timer_cycle = 0
                # Reset timer aléatoire pour éviter la synchro parfaite
                self.timer_cycle = random.randint(-10, 10)

        # 3. Prise de décision (Cerveau Cognitif)
        if not self.is_transmitting:
            self.mode = "VEILLE"
            self.couleur = "lightgray"
            self.rayon = 2
            self.alpha = 0.2
        else:
            self.alpha = 0.8
            if rssi > -65:
                self.mode = "HAUT DÉBIT"
                self.couleur = "lime" # Vert fluo
                self.rayon = 15 
            elif rssi > -85:
                self.mode = "MOYEN"
                self.couleur = "orange"
                self.rayon = 30
            else:
                self.mode = "BOOST (URGENCE)"
                self.couleur = "red"
                self.rayon = 60

        return dist, rssi

class Simulation3D:
    def __init__(self, nb_bots):
        self.fig = plt.figure(figsize=(12, 8), facecolor='black') # Fond noir pour style "Hacker"
        self.ax = self.fig.add_subplot(111, projection='3d')
        self.ax.set_facecolor('black')
        
        # Paramètres Axes
        self.ax.set_xlim(-LIMITES, LIMITES)
        self.ax.set_ylim(-LIMITES, LIMITES)
        self.ax.set_zlim(0, 100)
        
        # Cacher les axes pour faire plus propre
        self.ax.grid(False)
        self.ax.axis('off') 
        
        # Init Nœuds
        self.user_node = Node(is_user=True)
        self.bots = [Node(is_user=False, id_node=i) for i in range(nb_bots)]
        self.nodes = [self.user_node] + self.bots
        
        self.souris_x, self.souris_y = 0, 0

        # Gestion Input
        self.fig.canvas.mpl_connect('motion_notify_event', self.on_mouse_move)
        self.fig.canvas.mpl_connect('key_press_event', self.on_key_press)
        self.fig.canvas.mpl_connect('key_release_event', self.on_key_release)
        
        # Texte Info
        self.info_text = self.fig.text(0.05, 0.9, "", color='white', fontsize=10, fontfamily='monospace')

    def on_mouse_move(self, event):
        if event.xdata and event.ydata:
            self.souris_x = event.xdata
            self.souris_y = event.ydata

    def on_key_press(self, event):
        if event.key == ' ': self.user_node.is_transmitting = True

    def on_key_release(self, event):
        if event.key == ' ': self.user_node.is_transmitting = False

    def update(self, frame):
        self.ax.clear()
        self.ax.set_xlim(-LIMITES, LIMITES)
        self.ax.set_ylim(-LIMITES, LIMITES)
        self.ax.set_zlim(0, 100)
        self.ax.axis('off')
        
        # Dessiner la Base (Tour centrale)
        self.ax.plot([0,0], [0,0], [0, 80], color='white', linewidth=1, alpha=0.5)
        self.ax.scatter([0], [0], [80], color='white', s=100, marker='^') # Antenne

        # Grille Sol (Cyberpunk style)
        xx, yy = np.meshgrid(range(-LIMITES, LIMITES, 40), range(-LIMITES, LIMITES, 40))
        self.ax.plot_wireframe(xx, yy, np.zeros_like(xx), color='cyan', alpha=0.1)

        txt_display = "--- CAPTEUR PILOTE ---\n"

        for node in self.nodes:
            # Déplacement
            node.deplacer(self.souris_x, self.souris_y)
            
            # Décision IA
            dist, rssi = node.logique_ia()
            
            # Dessin
            if node.is_transmitting:
                # Lien vers la base
                self.ax.plot([0, node.x], [0, node.y], [80, node.z], 
                             color=node.couleur, alpha=0.5, linewidth=0.5)
                
                # Cercle de puissance (Simplifié pour fluidité)
                self.ax.scatter([node.x], [node.y], [node.z], 
                                s=node.rayon*10, color=node.couleur, alpha=0.3, edgecolors='none')
            
            # Le Point représentant le nœud
            marker = 'D' if node.is_user else ('^' if node.type_mouvement == "LINEAIRE" else 'o')
            size = 100 if node.is_user else 30
            color_node = 'cyan' if node.is_user else node.couleur
            
            self.ax.scatter([node.x], [node.y], [node.z], 
                           color=color_node, s=size, marker=marker, edgecolors='white')

            # Info User
            if node.is_user:
                txt_display += f"Signal RSSI : {rssi:.1f} dBm\n"
                txt_display += f"Mode IA : {node.mode}\n"
                txt_display += f"Transmission : {'OUI' if node.is_transmitting else 'NON (Veille)'}"

        self.info_text.set_text(txt_display)

# --- LANCEMENT ---
try:
    nb = int(input("Nombre de bots volants (ex: 15) : "))
except:
    nb = 15

sim = Simulation3D(nb_bots=nb)
# interval=30 pour que ce soit rapide (33 fps environ)
ani = animation.FuncAnimation(sim.fig, sim.update, frames=200, interval=30, blit=False)
plt.show()