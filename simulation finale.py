import tkinter as tk
from tkinter import ttk, messagebox
import math
import random
import time
import threading
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure
from collections import deque

# ==========================================
# 1. PARAMÈTRES & PHYSIQUE
# ==========================================
ENERGIE_INIT = 5000.0  # Joules
PACKET_SIZE = 1024     # bits (pour calcul débit)

# Modèle de consommation (Thèse Chap 4 - Energy Model)
# E_tx(d) = E_elec + E_amp * d^2
E_ELEC = 0.5      # Coût électronique de base (uJ)
E_AMP = 0.0001    # Coût amplificateur par pixel² (Simplification de m²)
COST_RX = 0.5     # Coût réception fixe
COST_IDLE = 0.05  # Veille
COST_SLEEP = 0.001

# ==========================================
# 2. MOTEUR COGNITIF (IA)
# ==========================================
class CognitiveEngine:
    def analyze(self, nodes, app_type):
        """Décision basée sur la densité et le trafic"""
        if not nodes: return {}, {}
        
        # Calcul densité moyenne
        avg_range = sum(n.radio_range for n in nodes) / len(nodes)
        avg_neighbors = 0
        for n in nodes:
            nb = sum(1 for o in nodes if n != o and n.distance(o) <= n.radio_range)
            avg_neighbors += nb
        avg_neighbors /= len(nodes)

        decision = {"proto": "AODV", "sleep": False, "duty": 100, "reason": ""}
        bad_decision = {"proto": "DSDV", "sleep": True, "duty": 20}

        # Logique
        if app_type == "Haut Débit":
            decision["proto"] = "AODV"
            decision["sleep"] = False
            decision["reason"] = "Priorité Débit -> Sommeil désactivé. AODV pour la charge."
            # Le pire : DSDV (overhead) + Sommeil (perte paquets)
            bad_decision = {"proto": "DSDV", "sleep": True, "duty": 50}
            
        elif app_type == "Burst":
            decision["proto"] = "AODV"
            decision["sleep"] = True
            decision["duty"] = 20
            decision["reason"] = "Économie max -> Duty Cycle bas. AODV réactif."
            bad_decision = {"proto": "AODV", "sleep": False, "duty": 100}
            
        elif app_type == "Régulier":
            # Si réseau très dense, on baisse la puissance (suggestion) ou on change de proto
            if avg_neighbors > 8:
                decision["proto"] = "AODV"
                decision["reason"] = "Réseau dense -> DSDV saturerait. AODV choisi."
            else:
                decision["proto"] = "DSDV"
                decision["reason"] = "Réseau stable -> DSDV optimal."
            decision["sleep"] = True
            decision["duty"] = 50

        return decision, bad_decision

# ==========================================
# 3. OBJETS PHYSIQUES
# ==========================================
class Node:
    def __init__(self, canvas, id, x, y):
        self.canvas = canvas
        self.id = id
        self.x = x
        self.y = y
        self.energy = ENERGIE_INIT
        self.radio_range = 100.0 # Portée par défaut (variable)
        self.state = "IDLE"
        self.is_selected = False
        
        # Graphique
        self.body = canvas.create_oval(x-10, y-10, x+10, y+10, fill="#4CAF50", tags=f"n{id}")
        self.lbl = canvas.create_text(x, y-20, text=f"N{id}", font=("Arial", 8, "bold"), tags=f"n{id}")
        
        # Cercle de portée (affiché si sélectionné ou transmission)
        self.range_c = canvas.create_oval(x-100, y-100, x+100, y+100, outline="#2196F3", width=1, state='hidden', tags=f"r{id}")
        self.update_range_visual()

    def set_range(self, r):
        self.radio_range = float(r)
        self.update_range_visual()

    def update_range_visual(self):
        r = self.radio_range
        self.canvas.coords(self.range_c, self.x-r, self.y-r, self.x+r, self.y+r)

    def distance(self, other):
        return math.sqrt((self.x - other.x)**2 + (self.y - other.y)**2)

    def get_tx_cost(self):
        # Formule Physique : Coût = Base + Coût_Ampli * Distance^2
        return E_ELEC + E_AMP * (self.radio_range ** 2)

    def consume(self, amount):
        self.energy -= amount
        if self.energy < 0: self.energy = 0
        self.update_color()

    def update_color(self):
        color = "#4CAF50" # Vert (Full)
        if self.energy <= 0: color = "black"
        elif self.state == "SLEEP": color = "#EEEEEE"
        elif self.state == "TX": color = "#2962FF" # Bleu fort
        elif self.state == "RX": color = "#FF9800" # Orange
        elif self.energy < ENERGIE_INIT * 0.3: color = "#F44336" # Rouge (Low batt)
        
        # Si sélectionné, on met un contour jaune
        outline = "yellow" if self.is_selected else "black"
        width = 3 if self.is_selected else 1
        
        self.canvas.itemconfig(self.body, fill=color, outline=outline, width=width)

# ==========================================
# 4. DASHBOARD ANALYTIQUE
# ==========================================
class Dashboard:
    def __init__(self, parent):
        self.figure = Figure(figsize=(5, 8), dpi=90) # Plus haut
        
        # 1. Énergie
        self.ax1 = self.figure.add_subplot(311)
        self.ax1.set_title("Énergie Moyenne (J)")
        self.line_ia, = self.ax1.plot([], [], 'g-', label="IA")
        self.line_bad, = self.ax1.plot([], [], 'r--', label="Simu Pire Cas")
        self.ax1.legend(fontsize='x-small')
        self.ax1.grid(True, alpha=0.3)

        # 2. Débit Instantané (Throughput)
        self.ax2 = self.figure.add_subplot(312)
        self.ax2.set_title("Débit Instantané (kbits/s)")
        self.line_th, = self.ax2.plot([], [], 'b-', label="Débit Réel")
        self.ax2.grid(True, alpha=0.3)

        # 3. Batterie vs Distance (Analyse Physique)
        self.ax3 = self.figure.add_subplot(313)
        self.ax3.set_title("Impact Portée sur Batterie")
        self.ax3.set_xlabel("Nœuds")
        self.ax3.set_ylabel("% Batterie")
        self.bars = self.ax3.bar([], [])
        
        self.figure.tight_layout()
        self.canvas = FigureCanvasTkAgg(self.figure, master=parent)
        self.canvas.get_tk_widget().pack(fill=tk.BOTH, expand=True)

        self.times = []
        self.e_ia_data = []
        self.e_bad_data = []
        self.th_data = []
        
        # Buffer pour calcul débit glissant (sur 1s)
        self.packet_window = deque() 

    def update(self, time_now, e_ia, e_bad, new_packets):
        self.times.append(time_now)
        self.e_ia_data.append(e_ia)
        self.e_bad_data.append(e_bad)
        
        # Calcul débit
        self.packet_window.append((time_now, new_packets))
        # Retirer vieux paquets (> 1s)
        while self.packet_window and self.packet_window[0][0] < time_now - 1.0:
            self.packet_window.popleft()
        
        bits_per_sec = sum(p[1] for p in self.packet_window) * PACKET_SIZE / 1000.0
        self.th_data.append(bits_per_sec)

        # Update plots
        self.line_ia.set_data(self.times, self.e_ia_data)
        self.line_bad.set_data(self.times, self.e_bad_data)
        self.line_th.set_data(self.times, self.th_data)
        
        for ax in [self.ax1, self.ax2]:
            ax.relim()
            ax.autoscale_view()
            
        self.canvas.draw()

    def update_bar(self, energies):
        self.ax3.cla()
        self.ax3.set_title("État Batteries")
        # Colormap : Vert -> Rouge
        colors = ['green' if e > 50 else 'red' for e in energies]
        self.ax3.bar(range(len(energies)), energies, color=colors)
        self.ax3.set_ylim(0, 100)
        self.canvas.draw()

# ==========================================
# 5. APPLICATION PRINCIPALE
# ==========================================
class PhysicsSimulator:
    def __init__(self, root):
        self.root = root
        self.root.title("RCSF Simulator : Physics & Cross-Layer Optimization")
        self.root.geometry("1500x900")
        
        self.nodes = []
        self.selected_node = None
        self.engine = CognitiveEngine()
        self.running = False
        
        self.config = {"proto": "AODV", "sleep": False, "duty": 100}
        self.bad_config = None
        self.sim_time = 0.0
        
        self.setup_ui()

    def setup_ui(self):
        # --- GAUCHE : COMMANDES ---
        left = ttk.Frame(self.root, padding=10, width=300)
        left.pack(side=tk.LEFT, fill=tk.Y)
        
        # 1. Scénario
        ttk.Label(left, text="1. SCÉNARIO", font=("Arial", 11, "bold")).pack(anchor='w')
        self.app_var = tk.StringVar(value="Régulier")
        ttk.Combobox(left, textvariable=self.app_var, values=["Régulier", "Haut Débit", "Burst"]).pack(fill=tk.X)
        
        ttk.Button(left, text="Générer Topologie (Aléatoire)", command=self.gen_nodes).pack(fill=tk.X, pady=5)

        # 2. Paramètres Physiques (NOUVEAU)
        ttk.Separator(left).pack(fill=tk.X, pady=15)
        ttk.Label(left, text="2. PHYSIQUE & RADIO", font=("Arial", 11, "bold")).pack(anchor='w')
        
        self.lbl_selected = tk.Label(left, text="Aucun nœud sélectionné", fg="gray")
        self.lbl_selected.pack(pady=5)
        
        ttk.Label(left, text="Puissance TX / Portée (px):").pack(anchor='w')
        self.scale_power = tk.Scale(left, from_=30, to=300, orient=tk.HORIZONTAL, command=self.on_scale_change)
        self.scale_power.set(100)
        self.scale_power.pack(fill=tk.X)

        tk.Label(left, text="Note: Énergie consommée = k * Distance²\nAugmenter la portée tue la batterie !", font=("Arial", 8, "italic"), fg="red", bg="#f0f0f0").pack()
        # 3. IA
        ttk.Separator(left).pack(fill=tk.X, pady=15)
        btn_ia = tk.Button(left, text="ACTIVER L'IA COGNITIVE", bg="#6200EA", fg="white", font=("bold"), command=self.run_ia)
        btn_ia.pack(fill=tk.X, pady=10)
        self.lbl_decision = tk.Label(left, text="...", bg="#F0F0F0", justify=tk.LEFT)
        self.lbl_decision.pack(fill=tk.X)

        # 4. Simulation
        ttk.Separator(left).pack(fill=tk.X, pady=15)
        self.btn_run = tk.Button(left, text="▶ DÉMARRER", bg="#E0E0E0", state=tk.DISABLED, command=self.toggle_sim)
        self.btn_run.pack(fill=tk.X)

        # --- CENTRE : VISUEL ---
        center = ttk.Frame(self.root)
        center.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.canvas = tk.Canvas(center, bg="white")
        self.canvas.pack(fill=tk.BOTH, expand=True)
        self.canvas.bind("<ButtonPress-1>", self.on_canvas_click)
        self.canvas.bind("<B1-Motion>", self.on_canvas_drag)

        # --- DROITE : DASHBOARD ---
        right = ttk.Frame(self.root, width=400)
        right.pack(side=tk.RIGHT, fill=tk.Y)
        self.dashboard = Dashboard(right)

    def gen_nodes(self):
        self.running = False
        self.canvas.delete("all")
        self.nodes = []
        for i in range(25):
            x, y = random.randint(50, 700), random.randint(50, 700)
            self.nodes.append(Node(self.canvas, i, x, y))
        self.lbl_decision.config(text="Topologie prête.")
        self.btn_run.config(state=tk.NORMAL)

    def on_canvas_click(self, event):
        item = self.canvas.find_closest(event.x, event.y)[0]
        tags = self.canvas.gettags(item)
        
        # Deselect all
        for n in self.nodes:
            n.is_selected = False
            self.canvas.itemconfig(f"r{n.id}", state='hidden') # Cacher portée
            n.update_color()
            
        self.selected_node = None
        self.lbl_selected.config(text="Aucun nœud sélectionné")

        for t in tags:
            if t.startswith("n"):
                nid = int(t[1:])
                node = self.nodes[nid]
                self.selected_node = node
                node.is_selected = True
                self.canvas.itemconfig(f"r{nid}", state='normal') # Voir portée
                self.scale_power.set(node.radio_range)
                self.lbl_selected.config(text=f"Nœud {nid} sélectionné\nBatterie: {node.energy:.1f} J", fg="blue")
                node.update_color()
                break

    def on_canvas_drag(self, event):
        if self.selected_node:
            dx = event.x - self.selected_node.x
            dy = event.y - self.selected_node.y
            self.selected_node.x = event.x
            self.selected_node.y = event.y
            
            # Move visuals
            self.canvas.move(f"n{self.selected_node.id}", dx, dy)
            self.canvas.move(f"r{self.selected_node.id}", dx, dy)

    def on_scale_change(self, val):
        if self.selected_node:
            self.selected_node.set_range(val)
            # Mise à jour du coût affiché pour pédagogie
            cost = self.selected_node.get_tx_cost()
            self.lbl_selected.config(text=f"Nœud {self.selected_node.id}\nPortée: {val}px\nCoût TX: {cost:.2f} uJ")

    def run_ia(self):
        best, bad = self.engine.analyze(self.nodes, self.app_var.get())
        self.config = best
        self.bad_config = bad
        
        txt = f"IA: {best['proto']} | MAC: {'Sommeil' if best['sleep'] else 'Actif'}\n{best['reason']}"
        self.lbl_decision.config(text=txt, fg="#2E7D32")
        self.btn_run.config(bg="#4CAF50", fg="white")

    def toggle_sim(self):
        if not self.running:
            self.running = True
            self.btn_run.config(text="ARRÊTER", bg="#F44336")
            self.sim_time = 0
            self.bad_energy_simulated = sum(n.energy for n in self.nodes)
            threading.Thread(target=self.loop, daemon=True).start()
        else:
            self.running = False
            self.btn_run.config(text="▶ DÉMARRER", bg="#4CAF50")

    def loop(self):
        while self.running:
            start_loop = time.time()
            self.sim_time += 0.1
            
            packets_this_tick = 0
            total_energy = 0
            
            # Gestion Sommeil
            is_sleep_cycle = False
            if self.config['sleep']:
                cycle_duration = 2.0
                active_ratio = self.config['duty'] / 100.0
                if (self.sim_time % cycle_duration) > (cycle_duration * active_ratio):
                    is_sleep_cycle = True

            # 1. Mise à jour Nœuds
            for n in self.nodes:
                if n.energy <= 0: continue
                
                # État
                if is_sleep_cycle:
                    n.state = "SLEEP"
                    n.consume(COST_SLEEP)
                else:
                    n.state = "IDLE"
                    n.consume(COST_IDLE)
                    if self.config['proto'] == "DSDV": n.consume(0.2) # Overhead DSDV
                
                total_energy += n.energy
                
                # Update graphique différé
                if int(self.sim_time * 10) % 2 == 0: # Moins fréquent pour perf
                    self.root.after(0, n.update_color)

            # 2. Trafic
            if not is_sleep_cycle:
                # Proba d'émission
                prob = 0.05
                if self.app_var.get() == "Haut Débit": prob = 0.4
                elif self.app_var.get() == "Burst": 
                    prob = 0.8 if int(self.sim_time)%5==0 else 0.0
                
                # Tentative d'envoi
                candidates = [n for n in self.nodes if n.energy > 0 and n.state != "SLEEP"]
                if len(candidates) >= 2 and random.random() < prob:
                    src, dst = random.sample(candidates, 2)
                    success = self.transmit(src, dst)
                    if success: packets_this_tick += 1

            # 3. Simulation "Shadow" (Le mauvais choix)
            # On simule mathématiquement la perte d'énergie du mauvais choix
            bad_cost = COST_SLEEP if (self.bad_config['sleep'] and is_sleep_cycle) else COST_IDLE
            if self.bad_config['proto'] == "DSDV": bad_cost += 0.2
            self.bad_energy_simulated -= (bad_cost * len(self.nodes))
            # On suppose que le mauvais choix consomme aussi en TX/RX
            if random.random() < prob: self.bad_energy_simulated -= (5 + 3)

            # 4. Update Dashboard
            if int(self.sim_time * 10) % 5 == 0:
                avg_e = total_energy / len(self.nodes)
                avg_bad = self.bad_energy_simulated / len(self.nodes)
                self.root.after(0, lambda: self.dashboard.update(self.sim_time, avg_e, avg_bad, packets_this_tick))
                
                # Bar chart batteries
                energies = [(n.energy/ENERGIE_INIT)*100 for n in self.nodes]
                self.root.after(0, lambda: self.dashboard.update_bar(energies))

            time.sleep(0.05)

    def transmit(self, src, dst):
        # Coût TX dépend de la portée ! (Physique)
        tx_cost = src.get_tx_cost()
        src.consume(tx_cost)
        
        # Animation
        self.root.after(0, lambda: self.draw_anim(src, dst, tx_cost))
        
        dist = src.distance(dst)
        
        # Réception ?
        if dist <= src.radio_range:
            if dst.state != "SLEEP" and dst.energy > 0:
                dst.consume(COST_RX)
                return True
        return False

    def draw_anim(self, src, dst, cost):
        # Onde
        r = src.radio_range
        wave = self.canvas.create_oval(src.x-r, src.y-r, src.x+r, src.y+r, outline="#2196F3", width=2)
        self.canvas.after(200, lambda: self.canvas.delete(wave))
        
        # Line if success
        if src.distance(dst) <= r:
            l = self.canvas.create_line(src.x, src.y, dst.x, dst.y, fill="green", width=2, arrow=tk.LAST)
            self.canvas.after(300, lambda: self.canvas.delete(l))

if __name__ == "__main__":
    root = tk.Tk()
    app = PhysicsSimulator(root)
    root.mainloop()