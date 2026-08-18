import numpy as np
import matplotlib.pyplot as plt
import matplotlib.animation as animation
from matplotlib.patches import Circle, FancyArrowPatch

class SimulationInteractive:
    def __init__(self):
        # Configuration de la fenêtre
        self.fig, self.ax = plt.subplots(figsize=(12, 9))
        self.ax.set_xlim(-100, 100)
        self.ax.set_ylim(-100, 100)
        self.ax.set_title("DÉMO LIVE : Protocole Cognitif & Prédictif\n(Bougez la souris = Déplacement | Maintenez ESPACE = Transmettre)", fontsize=14, fontweight='bold')
        self.ax.set_xlabel("Distance (mètres)")
        self.ax.grid(True, linestyle='--', alpha=0.3)
        
        # --- ETAT DU SYSTEME ---
        self.souris_x = 20
        self.souris_y = 20
        self.is_transmitting = False # Si on appuie sur ESPACE
        self.energie = 100.0
        self.historique_position = [] # Pour calculer la vitesse (Prédiction)
        
        # --- ÉLÉMENTS GRAPHIQUES ---
        # 1. Station de Base (Centre)
        self.base = Circle((0, 0), 3, color='black', zorder=10, label="Station de Base")
        self.ax.add_patch(self.base)
        self.ax.text(0, -8, "BASE", ha='center', fontsize=10, fontweight='bold')

        # 2. Le Capteur (Souris)
        self.capteur, = self.ax.plot([], [], 'D', color='blue', markersize=12, zorder=10, label="Votre Capteur")
        
        # 3. Zone de Couverture (Le "Champ" radio)
        self.champ = Circle((0, 0), 10, color='gray', alpha=0.3, zorder=5)
        self.ax.add_patch(self.champ)
        
        # 4. Flèche de transmission (Visible quand on envoie)
        self.fleche = self.ax.annotate("", xy=(0,0), xytext=(0,0),
                                       arrowprops=dict(arrowstyle="->", lw=3, color="black"))
        self.fleche.set_visible(False)

        # 5. Tableau de bord (Texte)
        self.info_box = self.ax.text(-95, 95, "", fontsize=11, va='top', 
                                     bbox=dict(boxstyle="round", facecolor='white', alpha=0.9))

        # --- GESTION ÉVÉNEMENTS (Clavier/Souris) ---
        self.fig.canvas.mpl_connect('motion_notify_event', self.on_mouse_move)
        self.fig.canvas.mpl_connect('key_press_event', self.on_key_press)
        self.fig.canvas.mpl_connect('key_release_event', self.on_key_release)

    def on_mouse_move(self, event):
        if event.xdata and event.ydata:
            self.souris_x = event.xdata
            self.souris_y = event.ydata

    def on_key_press(self, event):
        if event.key == ' ':
            self.is_transmitting = True

    def on_key_release(self, event):
        if event.key == ' ':
            self.is_transmitting = False

    def calcul_physique_et_ia(self):
        # 1. Calcul Distance
        dist = np.sqrt(self.souris_x**2 + self.souris_y**2)
        
        # 2. Calcul Vitesse (Prédiction)
        self.historique_position.append(dist)
        if len(self.historique_position) > 5: self.historique_position.pop(0)
        
        vitesse = 0
        if len(self.historique_position) >= 2:
            vitesse = self.historique_position[-1] - self.historique_position[-2]
        
        # IA : Détection de mouvement brusque vers l'extérieur
        eloignement_rapide = vitesse > 1.5 # Le capteur fuit la base rapidement

        # 3. Calcul RSSI (Signal théorique)
        rssi = -40 - (20 * np.log10(dist if dist > 1 else 1))

        # --- CERVEAU DU CAPTEUR (DECISION) ---
        mode = ""
        couleur = ""
        rayon = 0
        conso = 0
        
        if not self.is_transmitting:
            # CAS 1 : MODE VEILLE (IDLE)
            # Le capteur ne transmet pas. L'IA coupe tout.
            mode = "VEILLE (SLEEP)"
            couleur = "gray"
            rayon = 10 # Rayon minimum juste pour écouter le "ping" de la base
            conso = 0.01 # Consommation négligeable
            
        else:
            # CAS 2 : TRANSMISSION ACTIVE -> L'IA doit choisir le débit/puissance
            
            if eloignement_rapide:
                # PREDICITION ! L'IA voit que vous partez vite
                mode = "PRÉDICTION : ANTICIPATION DE CHUTE !"
                couleur = "purple" # Couleur spéciale IA
                rayon = dist + 40 # On booste énormément la portée par sécurité
                conso = 0.6
                debit = "Moyen"
                
            elif rssi > -60:
                # Proche : On privilégie la VITESSE
                mode = "HAUT DÉBIT (2 Mbps) - ÉCO"
                couleur = "green"
                rayon = dist + 10 # Juste ce qu'il faut
                conso = 0.2
                debit = "Max"
                
            elif rssi > -80:
                # Moyen : On équilibre
                mode = "DÉBIT STANDARD (Adaptatif)"
                couleur = "orange"
                rayon = dist + 20
                conso = 0.4
                debit = "Moyen"
                
            else:
                # Loin : On privilégie la FIABILITÉ (survie du lien)
                mode = "ROBUSTESSE (250 kbps) - BOOST"
                couleur = "red"
                rayon = 120 # Max power
                conso = 0.9 # Ça consomme beaucoup
                debit = "Min"

        return dist, rssi, mode, couleur, rayon, conso, vitesse

    def update(self, frame):
        dist, rssi, mode, couleur, rayon, conso, vitesse = self.calcul_physique_et_ia()
        
        # Mise à jour Energie
        self.energie -= conso
        if self.energie <= 0: self.energie = 100 # Reset pour la démo

        # --- MISE A JOUR VISUELS ---
        
        # 1. Position Capteur
        self.capteur.set_data([self.souris_x], [self.souris_y])
        
        # 2. Champ Radio (Cercle)
        self.champ.set_center((self.souris_x, self.souris_y))
        self.champ.set_radius(rayon)
        self.champ.set_color(couleur)
        # Si on transmet, le cercle est opaque, sinon transparent (veille)
        self.champ.set_alpha(0.3 if self.is_transmitting else 0.1) 

        # 3. Flèche de données
        if self.is_transmitting:
            self.fleche.set_visible(True)
            # La flèche part du capteur vers la base (0,0)
            self.fleche.xy = (0, 0)
            self.fleche.set_position((self.souris_x, self.souris_y))
        else:
            self.fleche.set_visible(False)

        # 4. Texte d'info
        etat_clavier = "TRANSMISSION (ESPACE)" if self.is_transmitting else "AU REPOS (Pas de touche)"
        txt_ia = f"LOGIQUE IA :\n{mode}"
        
        info = (
            f"ÉTAT CAPTEUR : {etat_clavier}\n"
            f"Distance : {dist:.1f} m\n"
            f"Signal (RSSI) : {rssi:.1f} dBm\n"
            f"Vitesse Déplacement : {abs(vitesse):.2f}\n"
            f"-------------------------------\n"
            f"{txt_ia}\n"
            f"-------------------------------\n"
            f"Batterie : {self.energie:.1f} %"
        )
        self.info_box.set_text(info)
        
        # Changer la couleur du texte IA pour l'impact visuel
        self.info_box.set_color('black')
        if "PRÉDICTION" in mode: self.info_box.set_color('purple')

        return self.capteur, self.champ, self.info_box, self.fleche

# Lancer l'animation
sim = SimulationInteractive()
ani = animation.FuncAnimation(sim.fig, sim.update, frames=200, interval=50, blit=False)
plt.show()