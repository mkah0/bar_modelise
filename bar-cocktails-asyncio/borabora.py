#!/usr/bin/env python3
"""
Simulation d'un bar à cocktails avec un serveur et un bariste.

Version asynchrone instrumentée :
- De nombreux print() permettent de suivre l'exécution en temps réel
- Arrêt propre : timeout de 2s sur la phase finale de service
"""

import asyncio
import re
import sys
import time


def info(msg):
    """Print horodaté pour suivre l'exécution."""
    t = time.time() - START_TIME
    print(f"[{t:5.2f}s] {msg}", flush=True)


# ============================================================
# CLASSE DE BASE : LOGGABLE
# ============================================================
class Logable:
    def __init__(self, name, verbose):
        self.name = name
        self.verbose = verbose

    def log(self, msg):
        if self.verbose:
            print(f"[{self.name}] {msg}", file=logf, flush=True)


# ============================================================
# ACCESSOIRES : Pic et Bar
# ============================================================
class Accessoire(asyncio.Queue, Logable):
    def __init__(self, name, verbose):
        asyncio.Queue.__init__(self)
        Logable.__init__(self, name, verbose)
        info(f"🔧 Création accessoire '{name}'")


class Pic(Accessoire):
    async def embrocher(self, postit):
        info(f"📍 {self.name}.embrocher() : on va put() le post-it '{postit}'")
        await self.put(postit)
        info(f"📍 {self.name}.embrocher() : terminé, taille={self.qsize()}")
        self.log(f"post-it '{postit}' embroché, {self.qsize()} post-it(s) à traiter")

    async def liberer(self):
        info(f"📍 {self.name}.liberer() : attente d'un post-it (get())...")
        postit = await self.get()
        info(f"📍 {self.name}.liberer() : post-it '{postit}' récupéré, taille restante={self.qsize()}")
        self.log(f"post-it '{postit}' libéré, {self.qsize()} post-it(s) restant(s)")
        return postit


class Bar(Accessoire):
    async def recevoir(self, commande):
        info(f"🍸 {self.name}.recevoir() : on va put() la commande '{commande}'")
        await self.put(commande)
        info(f"🍸 {self.name}.recevoir() : terminé, taille={self.qsize()}")
        self.log(f"'{commande}' posée, {self.qsize()} commande(s) à servir")

    async def evacuer(self):
        info(f"🍸 {self.name}.evacuer() : attente d'une commande (get())...")
        commande = await self.get()
        info(f"🍸 {self.name}.evacuer() : commande '{commande}' évacuée, taille restante={self.qsize()}")
        self.log(f"'{commande}' évacuée, {self.qsize()} commande(s) restante(s)")
        return commande


# ============================================================
# CLIENTS
# ============================================================
class Clients:
    def __init__(self, fname, verbose=True):
        self.name = "clients"
        self.verbose = verbose
        self.commandes = []

        info(f"📖 Lecture du fichier '{fname}'")
        fmt = re.compile(r"(\d+)\s+(.*)")
        with open(fname, "r") as f:
            for i, line in enumerate(f, 1):
                found = fmt.search(line.strip())
                if found:
                    when = int(found.group(1))
                    what = found.group(2)
                    commandes = what.split(",")
                    self.commandes.append((when, commandes))
                    info(f"   ligne {i} : délai={when}, commande={commandes}")
        info(f"📖 {len(self.commandes)} commande(s) chargée(s)")

    async def commande(self):
        if not self.commandes:
            info("📭 Clients.commande() : plus de commandes → None")
            return None

        when, what = self.commandes[0]
        if when > 0:
            info(f"⏳ Clients.commande() : attente de {when}s avant de rendre la commande {what}")
            await asyncio.sleep(when)

        self.commandes.pop(0)
        info(f"📬 Clients.commande() : retourne {what} (reste {len(self.commandes)} commande(s))")
        return what


# ============================================================
# EMPLOYÉS
# ============================================================
class Employé(Logable):
    def __init__(self, pic, bar, clients, name, verbose, productivite=1.0):
        Logable.__init__(self, name, verbose)
        self.pic = pic
        self.bar = bar
        self.clients = clients
        self.productivite = productivite
        self.lock = asyncio.Lock()
        info(f"👤 Création employé '{name}' (productivité={productivite})")
        self.log("prêt pour le service")

    async def pause(self, base=0.5):
        duree = base / self.productivite
        info(f"💤 {self.name} fait une pause de {duree:.2f}s")
        await asyncio.sleep(duree)


class Serveur(Employé):
    async def prendre_commande(self):
        info(f"🛎️  {self.name}.prendre_commande() : début")
        self.log("prêt pour prendre une nouvelle commande...")

        info(f"🛎️  {self.name} interroge les clients...")
        commande = await self.clients.commande()
        if commande is None:
            info(f"🛎️  {self.name}.prendre_commande() : aucune commande → return None")
            return None

        info(f"🛎️  {self.name} a obtenu : {commande}")
        self.log(f"j'ai la commande '{commande}'")
        await self.pause(0.2)

        self.log(f"j'écris sur le post-it '{commande}'")
        info(f"🛎️  {self.name} embroche sur le pic...")
        await self.pic.embrocher(commande)

        await self.pause(0.2)
        info(f"🛎️  {self.name}.prendre_commande() : fin")
        return commande

    async def servir(self):
        info(f"🍽️  {self.name}.servir() : début (tente d'évacuer le bar)")
        commande = await self.bar.evacuer()
        if commande is None:
            info(f"🍽️  {self.name}.servir() : rien à servir → return None")
            return None

        self.log(f"j'apporte la commande '{commande}'")
        for cocktail in commande:
            await self.pause(0.3)
            info(f"🍽️  {self.name} sert '{cocktail}'")
            self.log(f"je sers '{cocktail}'")

        info(f"🍽️  {self.name}.servir() : fin")
        return commande

    async def run(self):
        info(f"🚀 {self.name}.run() : démarrage")
        while True:
            info(f"🔄 {self.name}.run() : boucle → tentative de prendre commande")
            async with self.lock:
                info(f"🔒 {self.name} a le lock (prendre)")
                commande = await self.prendre_commande()
                info(f"🔓 {self.name} relâche le lock (prendre)")
            if commande is None:
                info(f"🔄 {self.name}.run() : plus de commandes → sortie de boucle")
                break

            info(f"🔄 {self.name}.run() : tentative de servir")
            async with self.lock:
                info(f"🔒 {self.name} a le lock (servir)")
                await self.servir()
                info(f"🔓 {self.name} relâche le lock (servir)")

            await asyncio.sleep(0)

        # --------------------------------------------------------
        # Phase finale : servir ce qui reste sur le bar.
        # On utilise wait_for() avec un timeout de 2s : si rien
        # n'arrive sur le bar pendant 2s, on considère que c'est fini.
        # --------------------------------------------------------
        info(f"🔄 {self.name}.run() : phase finale de service (timeout 2s)")
        while True:
            try:
                async with self.lock:
                    commande = await asyncio.wait_for(self.bar.evacuer(), timeout=2.0)
            except asyncio.TimeoutError:
                info(f"🔄 {self.name}.run() : bar vide depuis 2s → fin")
                break

            if commande is None:
                break

            self.log(f"j'apporte la commande '{commande}'")
            for cocktail in commande:
                await self.pause(0.3)
                info(f"🍽️  {self.name} sert '{cocktail}'")
                self.log(f"je sers '{cocktail}'")

        info(f"✅ {self.name}.run() : terminé")


class Bariste(Employé):
    async def preparer(self):
        info(f"🍹 {self.name}.preparer() : début (tente de libérer le pic)")
        commande = await self.pic.liberer()
        self.log(f"je commence la fabrication de '{commande}'")

        for cocktail in commande:
            await self.pause(0.4)
            info(f"🍹 {self.name} prépare '{cocktail}'")
            self.log(f"je prépare '{cocktail}'")

        self.log(f"la commande {commande} est prête")
        info(f"🍹 {self.name} dépose sur le bar...")
        await self.bar.recevoir(commande)
        info(f"🍹 {self.name}.preparer() : fin")
        return commande

    async def run(self):
        info(f"🚀 {self.name}.run() : démarrage")
        while True:
            try:
                info(f"🔄 {self.name}.run() : boucle → tentative de préparer")
                async with self.lock:
                    info(f"🔒 {self.name} a le lock")
                    await self.preparer()
                    info(f"🔓 {self.name} relâche le lock")
            except asyncio.CancelledError:
                info(f"🛑 {self.name}.run() : annulé")
                break


# ============================================================
# POINT D'ENTRÉE
# ============================================================
def usage():
    print(f"usage: {sys.argv[0]} fichier")
    sys.exit(1)


async def run_all(alice, bob):
    info("🎬 run_all() : création des tâches")
    alice_task = asyncio.create_task(alice.run())
    bob_task = asyncio.create_task(bob.run())

    info("🎬 run_all() : attente de la fin d'Alice")
    await alice_task
    info("🎬 run_all() : Alice a terminé")

    info("🎬 run_all() : annulation de Bob")
    bob_task.cancel()
    await asyncio.gather(bob_task, return_exceptions=True)
    info("🎬 run_all() : terminé")


if __name__ == "__main__":
    START_TIME = time.time()

    if len(sys.argv) != 2:
        usage()

    fcommandes = sys.argv[1]
    info(f"🎯 Fichier de commandes : {fcommandes}")

    logfile = "/tmp/borabora.log"
    logf = open(logfile, "w")
    info(f"📝 Logs dans {logfile}")
    print("\n---", file=logf, flush=True)

    info("🏗️  Construction des objets...")
    les_clients = Clients(fcommandes)
    le_pic = Pic(name="le_pic", verbose=True)
    le_bar = Bar(name="le_bar", verbose=True)

    bob = Bariste(le_pic, le_bar, les_clients, name="bob", verbose=True)
    alice = Serveur(le_pic, le_bar, les_clients, name="alice", verbose=True)

    info("▶️  Lancement de asyncio.run()")
    asyncio.run(run_all(alice, bob))
    info("🏁 FIN DU PROGRAMME")
