# 29 — Tiendas de ComparaYa (relevamiento)

> Fecha de consulta: 2026-12-25 (hora local). Fuente: https://comparaya.net/tiendas

## Cuántas hay y qué se guardó

- La página renderizada muestra **254 tiendas**; coincide con el listado extraído.
- `GET https://api.comparaya.net/api/stores` devolvió **255** registros ese día.
- Diferencia: **Default Store**, slug `default-migration`. La página lo filtra y no lo muestra.
- `/api/public-stats` informó `total_stores=258`, `total_products=1402565`, `updated_at=2026-12-25T08:01:53.114Z`. Ese contador no coincide con las tiendas visibles; para el listado manda la página.
- De las 254 visibles, **242** tienen productos y **12** tienen `product_count=0`: AliExpress, Bangho, ChangoMás, Compra Cierta, DIA, GameShop, Hiper Libertad, Open Sports, RM Insumos, Tidi, Venex, XT-PC.
- Suma de `product_count` de las visibles: **1,304,491**.
- No hay slugs, nombres ni `base_url` duplicados.

## Campos disponibles

`id`, `name`, `slug`, `logo`, `base_url`, `ratings.average`, `ratings.total_reviews`, `product_count`, `ventajas` (`envio_gratis_pct`, `envio_24h_pct`, `cuotas_sin_interes`, `descuento_1pago`).

**No hay provincia, ciudad, dirección, ubicación ni retiro.** La API no permite decidir cuáles están en Mendoza. Esa revisión queda para la segunda etapa, con fuentes de cada tienda.

## Listado alfabético de las 254 visibles

| # | Tienda | Slug | Dominio | Productos |
|---:|---|---|---|---:|
| 1 | 37 Bytes | `37-bytes` | 37bytes.com.ar | 24 |
| 2 | Acuario Insumos | `acuario-insumos` | insumosacuario.com.ar | 1846 |
| 3 | AliExpress | `aliexpress` | es.aliexpress.com | 0 |
| 4 | Amazfit | `amazfit` | amazfit.com.ar | 22 |
| 5 | Amonpul | `amonpul` | amonpul.com.ar | 1289 |
| 6 | Ansilta | `ansilta` | ansilta.com | 587 |
| 7 | AR-HARD | `ar-hard` | ar-hard.com.ar | 34 |
| 8 | ArmyTech | `armytech` | www.armytech.com.ar | 474 |
| 9 | AuraGamer | `auragamer` | auragamer.com.ar | 963 |
| 10 | Authogar | `authogar` | www.authogar.com | 4302 |
| 11 | Avellanas Bebés | `avellanas-bebes` | www.avellanasbebes.com | 81 |
| 12 | Ayres | `ayres` | www.ayres.com.ar | 826 |
| 13 | Bangho | `bangho` | www.bangho.com.ar | 0 |
| 14 | Beauty24 | `beauty24` | www.beauty24.com.ar | 2734 |
| 15 | Bebesit | `bebesit` | www.bebesit.com.ar | 51 |
| 16 | Beings | `beings` | www.beings.com.ar | 128 |
| 17 | Belmo | `belmo` | www.belmo.com.ar | 52 |
| 18 | Bensimon | `bensimon` | www.bensimon.com.ar | 275 |
| 19 | BGH | `bgh` | bgh.com.ar | 164 |
| 20 | BitHard | `bithard` | bithard.com.ar | 1040 |
| 21 | BLACK | `black` | www.black.com.ar | 6443 |
| 22 | Blaisten | `blaisten` | www.blaisten.com.ar | 800 |
| 23 | Bonjour Lulu | `bonjour-lulu` | www.bonjourlulu.com.ar | 709 |
| 24 | Bowen | `bowen` | bowen.com.ar | 400 |
| 25 | BracaTech | `bracatech` | www.bracatech.com.ar | 1738 |
| 26 | Briganti | `briganti` | briganti.com.ar | 3356 |
| 27 | Bringeri | `bringeri` | www.bringeri.com.ar | 1268 |
| 28 | Brooksfield | `brooksfield` | www.brooksfieldstore.com | 805 |
| 29 | Bross | `bross` | www.bross.com.ar | 720 |
| 30 | Bulonfer | `bulonfer` | www.bulonfer.com | 8448 |
| 31 | Cachavacha | `cachavacha` | cachavacha.com.ar | 811 |
| 32 | Cardón | `cardon` | cardon.com.ar | 944 |
| 33 | Carrefour | `carrefour` | www.carrefour.com.ar | 24530 |
| 34 | Casa del Audio | `casa-del-audio` | casadelaudio.com | 1743 |
| 35 | Casa Fight | `casa-fight` | www.casafight.com | 185 |
| 36 | Catycan | `catycan` | www.catycan.com.ar | 3957 |
| 37 | Cebra | `cebra` | www.cebra.com.ar | 4020 |
| 38 | Cetrogar | `cetrogar` | www.cetrogar.com.ar | 4606 |
| 39 | ChangoMás | `changomas` | www.masonline.com.ar | 0 |
| 40 | Cheeky | `cheeky` | www.cheeky.com.ar | 539 |
| 41 | Chelsea | `chelsea` | www.chelsea.com.ar | 1428 |
| 42 | Chicco | `chicco` | chicco.com.ar | 139 |
| 43 | Christener | `christener` | christener.com.ar | 116 |
| 44 | Click Gaming | `click-gaming` | clickgaming.com.ar | 1583 |
| 45 | Compel | `compel` | compel.com.ar | 2784 |
| 46 | Compra Cierta | `compra-cierta` | www.compracierta.com.ar | 0 |
| 47 | CompraGamer | `compragamer` | compragamer.com | 1521 |
| 48 | Compufan | `compufan` | www.compufanstore.com.ar | 689 |
| 49 | CompuGarden | `compugarden` | www.compugarden.com.ar | 30 |
| 50 | Coppel | `coppel` | www.coppel.com.ar | 5195 |
| 51 | Coto Digital | `coto` | www.coto.com.ar | 1493 |
| 52 | Creciendo | `creciendo` | www.creciendo.com | 1205 |
| 53 | Cristóbal Colón | `cristobal-colon` | www.cristobalcolon.com | 4456 |
| 54 | Crocs | `crocs` | www.crocs.com.ar | 562 |
| 55 | Crosshair Gaming | `crosshair-gaming` | crosshairgaming.com.ar | 2032 |
| 56 | Córdoba Notebooks | `cordoba-notebooks` | cordobanotebooks.com.ar | 51 |
| 57 | Cúspide | `cuspide` | cuspide.com | 163576 |
| 58 | D'Ricco | `dricco` | www.dricco.com.ar | 1134 |
| 59 | DeMuebles | `demuebles` | tienda.demuebles.com.ar | 152 |
| 60 | Devré | `devre` | www.devre.la | 1032 |
| 61 | Dexter | `dexter` | www.dexter.com.ar | 8739 |
| 62 | DHgate | `dhgate` | www.dhgate.com | 8305 |
| 63 | DIA | `dia` | diaonline.supermercadosdia.com.ar | 0 |
| 64 | Diamond System | `diamond-system` | www.diamondcomputacion.com.ar | 1486 |
| 65 | Dinobyte | `dinobyte` | dinobyte.ar | 2134 |
| 66 | Dionisio Díaz | `dionisio-diaz` | www.dionisiodiaz.com.ar | 234 |
| 67 | Easy | `easy` | www.easy.com.ar | 26348 |
| 68 | El Mundo del Juguete | `el-mundo-del-juguete` | www.elmundodeljuguete.com.ar | 6563 |
| 69 | Electrolux | `electrolux` | tienda.electrolux.com.ar | 126 |
| 70 | Ena Sport | `ena-sport` | www.enasport.com | 69 |
| 71 | Eneba | `eneba` | www.eneba.com | 48546 |
| 72 | Enjoy Computer | `enjoy-computer` | enjoycomputer.com.ar | 1982 |
| 73 | Espacio Electrónica | `espacio-electronica` | espacioelectronica.com | 105 |
| 74 | Estado Gamer | `estado-gamer` | estadogamer.com.ar | 50 |
| 75 | Farmacias Central Oeste | `central-oeste` | www.centraloeste.com.ar | 8356 |
| 76 | Farmacias del Pueblo | `farmacias-del-pueblo` | www.farmaciasdelpueblo.com.ar | 6790 |
| 77 | Farmacias Patagónicas | `farmacias-patagonicas` | www.farmaciaspatagonicas.com | 6778 |
| 78 | Farmacias Red | `farmacias-red` | www.farmaciasred.com.ar | 5767 |
| 79 | Farmacias Selma | `selma` | selmadigital.com | 3128 |
| 80 | Farmacias Vilela | `farmacias-vilela` | www.farmaciasvilela.com.ar | 3526 |
| 81 | Farmacity | `farmacity` | www.farmacity.com | 16268 |
| 82 | FarmaOnline | `farmaonline` | www.farmaonline.com | 8785 |
| 83 | FarmaPlus | `farmaplus` | www.farmaplus.com.ar | 5233 |
| 84 | Fila | `fila` | tienda.fila.com.ar | 266 |
| 85 | Fravega | `fravega` | www.fravega.com | 234272 |
| 86 | Full H4rd | `full-h4rd` | fullh4rd.com.ar | 516 |
| 87 | Fullblanc | `fullblanc` | fullblanc.com.ar | 397 |
| 88 | Game Center | `game-center` | gamecenterok.com | 3272 |
| 89 | Gamer Factory | `gamer-factory` | www.gamerfactory.com.ar | 825 |
| 90 | Gamersforever | `gamersforever` | gamersforever.com.ar | 535 |
| 91 | GameShop | `gameshop` | www.gameshop.com.ar | 0 |
| 92 | Gaming City | `gaming-city` | www.gamingcity.com.ar | 1414 |
| 93 | Gaming Point | `gaming-point` | gamingpoint.com.ar | 1276 |
| 94 | Garmin | `garmin` | garmin.com.ar | 868 |
| 95 | Gepetto | `gepetto` | gepetto.com.ar | 314 |
| 96 | Get The Look | `getthelook` | www.getthelook.com.ar | 2203 |
| 97 | Gezatek | `gezatek` | gezatek.com.ar | 1087 |
| 98 | GoldenTech Store | `goldentech` | www.goldentechstore.com.ar | 1466 |
| 99 | Golocan | `golocan` | golocan.com.ar | 39 |
| 100 | GomeriaYA | `gomeriaya` | gomeriaya.com | 185 |
| 101 | Gomería Central | `gomeria-central` | www.gomeriacentral.com | 623 |
| 102 | Gorila Games | `gorila-games` | www.gorilagames.com | 2901 |
| 103 | Grid | `grid` | www.grid.com.ar | 1941 |
| 104 | Grimoldi | `grimoldi` | www.grimoldi.com | 2109 |
| 105 | Grisino | `grisino` | www.grisino.com | 1603 |
| 106 | HardCore Computación | `hardcore` | hardcorecomputacion.com.ar | 721 |
| 107 | Hardloots | `hardloots` | hardloots.com.ar | 852 |
| 108 | Havaianas | `havaianas` | havaianas.com.ar | 104 |
| 109 | HF Tecnología | `hf-tecnologia` | www.hftecnologia.com.ar | 231 |
| 110 | Hiper Libertad | `hiper-libertad` | www.hiperlibertad.com.ar | 0 |
| 111 | Hipercolchonerías | `hipercolchonerias` | hipercolchonerias.com.ar | 363 |
| 112 | Hipermaq | `hipermaq` | hipermaq.com.ar | 637 |
| 113 | Hipermascotas | `hipermascotas` | www.hipermascotas.com.ar | 375 |
| 114 | Holy Haus | `holy-haus` | holyhaus.com.ar | 171 |
| 115 | Home Collection | `home-collection` | www.homecollection.com.ar | 391 |
| 116 | HydraXtreme | `hydraxtreme` | hydraxtreme.com | 448 |
| 117 | Hyper Gaming | `hyper-gaming` | www.hypergaming.com.ar | 658 |
| 118 | IgnaTech | `ignatech` | ignatech.com.ar | 6708 |
| 119 | Infinit | `infinit` | infiniteyewear.com | 445 |
| 120 | Integrados Argentinos | `integrados-argentinos` | www.integradosargentinos.com | 508 |
| 121 | iTech Store | `itech-store` | itechstore.com.ar | 71 |
| 122 | Jane Jones | `jane-jones` | janejones.com | 35 |
| 123 | Jugueterías Carrousel | `carrousel` | jugueteriascarrousel.com.ar | 872 |
| 124 | Juleriaque | `juleriaque` | www.juleriaque.com.ar | 3673 |
| 125 | Katech | `katech` | katech.com.ar | 2207 |
| 126 | Keter | `keter` | keter.com.ar | 62 |
| 127 | Kinderland | `kinderland` | www.kinderland.com.ar | 8930 |
| 128 | Kosiuko | `kosiuko` | www.kosiuko.com | 737 |
| 129 | La Espumería | `la-espumeria` | www.laespumeria.com | 209 |
| 130 | La Martina | `la-martina` | www.lamartina.com.ar | 721 |
| 131 | La Reyna de la Zapatilla | `la-reyna-de-la-zapatilla` | www.lareynadelazapatilla.com.ar | 878 |
| 132 | Legacy | `legacy` | www.legacy.com.ar | 330 |
| 133 | Lencería Avellaneda | `lenceria-avellaneda` | lenceriaavellaneda.com | 45 |
| 134 | Lenovo | `lenovo` | www.lenovo.com | 346 |
| 135 | LG Shop | `lg-shop` | shop.lg.com.ar | 62 |
| 136 | Lider Notebooks | `lider-notebooks` | lidernotebooks.com.ar | 68 |
| 137 | Liliana | `liliana` | liliana.com.ar | 168 |
| 138 | Liontech Gaming | `liontech` | www.liontech.com.ar | 949 |
| 139 | Longvie | `longvie` | longvie.com | 175 |
| 140 | Lutz Ferrando | `lutz-ferrando` | lutzferrando.com.ar | 414 |
| 141 | Macowens | `macowens` | www.macowens.com.ar | 450 |
| 142 | María Lolgi | `maria-lolgi` | www.marialolgi.com | 513 |
| 143 | Mateu Sports | `mateu-sports` | www.mateusports.com.ar | 2768 |
| 144 | Max Tecno | `max-tecno` | www.maxtecno.com.ar | 5169 |
| 145 | Maximus Gaming | `maximus` | www.maximus.com.ar | 972 |
| 146 | Megasoft | `megasoft` | www.megasoftargentina.com.ar | 421 |
| 147 | Megatek | `megatek` | www.megatekinformatica.com | 156 |
| 148 | Megatone | `megatone` | www.megatone.net | 5088 |
| 149 | Mercado Libre | `mercado-libre` | www.mercadolibre.com.ar | 202921 |
| 150 | Mercado Sitio | `mercado-sitio` | mercadositio.com | 460 |
| 151 | Mexx | `mexx` | www.mexx.com.ar | 321 |
| 152 | Mil Hojas Juegos | `mil-hojas-juegos` | milhojasjuegos.com.ar | 168 |
| 153 | Mimo | `mimo` | www.mimo.com.ar | 2117 |
| 154 | Mis Pichos | `mis-pichos` | mispichos.com | 2076 |
| 155 | Mistral | `mistral` | www.mistral.com.ar | 436 |
| 156 | Moov | `moov` | www.moov.com.ar | 3286 |
| 157 | Morph | `morph` | morph.com.ar | 1564 |
| 158 | Motorola | `motorola` | www.motorola.com.ar | 299 |
| 159 | MyM Computación | `mym-computacion` | www.mymcomputacion.com | 970 |
| 160 | Mía Secret | `mia-secret` | miasecret.com.ar | 327 |
| 161 | Naldo | `naldo` | www.naldo.com.ar | 4364 |
| 162 | Natural Life | `natural-life` | www.natural-life.com.ar | 4185 |
| 163 | Net Gaming | `net-gaming` | www.netgaming.ar | 1591 |
| 164 | Neumater | `neumater` | neumater.com.ar | 1136 |
| 165 | Neumáticos Rocca | `neumaticos-rocca` | neumaticosrocca.com.ar | 414 |
| 166 | New Balance | `new-balance` | www.newbalance.com.ar | 422 |
| 167 | Newsport | `newsport` | www.newsport.com.ar | 9481 |
| 168 | Nextgames | `nextgames` | nextgames.com.ar | 319 |
| 169 | Nez Perfumerías | `nez-perfumerias` | nezperfumerias.com.ar | 1113 |
| 170 | Novogar | `novogar` | www.novogar.com.ar | 1535 |
| 171 | Noxie Store | `noxie-store` | noxiestore.com | 517 |
| 172 | Nuevas Hogar | `nuevas-hogar` | www.nuevashogar.com.ar | 1066 |
| 173 | Old Bridge | `old-bridge` | www.oldbridge.com.ar | 318 |
| 174 | OnCity | `oncity` | oncity.com.ar | 50128 |
| 175 | Open Sports | `open-sports` | www.opensports.com.ar | 0 |
| 176 | Oster | `oster` | www.osterargentina.com | 72 |
| 177 | Paco García | `paco-garcia` | www.pacogarcia.com.ar | 3018 |
| 178 | Padel Store | `padel-store` | padelstore.com.ar | 480 |
| 179 | Paraíso Gamer | `paraiso-gamer` | paraisogamer.com.ar | 237 |
| 180 | Pardo | `pardo` | www.pardo.com.ar | 4019 |
| 181 | Perramus | `perramus` | www.perramus.com.ar | 597 |
| 182 | Peter Pan | `peter-pan` | peterpan.com.ar | 217 |
| 183 | Pets Vélez | `pets-velez` | petsvelez.com | 1912 |
| 184 | Pigmento | `pigmento` | www.perfumeriaspigmento.com.ar | 3898 |
| 185 | Planeta Descanso | `planeta-descanso` | www.planetadescanso.com.ar | 232 |
| 186 | Polistore (El Poli) | `polistore` | polistore.com.ar | 119 |
| 187 | Popys | `popys` | popys.com.ar | 1057 |
| 188 | Portal Store | `portal-tech` | portalstore.com.ar | 2353 |
| 189 | Portsaid | `portsaid` | www.portsaid.com.ar | 862 |
| 190 | Prestigio | `prestigio` | www.prestigio.com.ar | 2639 |
| 191 | Provincia Compras | `provincia-compras` | www.provinciacompras.com.ar | 81539 |
| 192 | Puma | `puma` | ar.puma.com | 1346 |
| 193 | Puppis | `puppis` | www.puppis.com.ar | 2907 |
| 194 | Randers | `randers` | www.randers.com.ar | 332 |
| 195 | Reebok | `reebok` | reebok.com.ar | 653 |
| 196 | Rever Pass | `rever-pass` | www.reverpass.com | 198 |
| 197 | RM Insumos | `rm-insumos` | www.rminsumos.com | 0 |
| 198 | Rocket Hard | `rocket-hard` | rockethard.com.ar | 957 |
| 199 | Rodo | `rodo` | www.rodo.com.ar | 1633 |
| 200 | Rouge | `rouge` | www.perfumeriasrouge.com | 4474 |
| 201 | Samsung Shop | `samsung` | shop.samsung.com | 445 |
| 202 | Saucony | `saucony` | saucony.com.ar | 379 |
| 203 | SBS Librerías | `sbs` | www.sbs.com.ar | 67605 |
| 204 | SCP Hardstore | `scp-hardstore` | www.scphardstore.com | 1855 |
| 205 | Seven Sport | `seven-sport` | www.sevensport.com.ar | 3711 |
| 206 | SevenGamer | `sevengamer` | sevengamer.com.ar | 330 |
| 207 | Shopee | `shopee` | shopee.com.ar | 1847 |
| 208 | ShopGamer | `shopgamer` | www.shopgamer.com.ar | 1133 |
| 209 | Siempre Farmacias | `siempre-farmacias` | siemprefarmacias.com.ar | 3890 |
| 210 | SilverHard | `silverhard` | www.silverhard.com | 1733 |
| 211 | Simmons | `simmons` | www.simmons.com.ar | 72 |
| 212 | Simplicity | `simplicity` | www.simplicity.com.ar | 4479 |
| 213 | Skechers | `skechers` | skechers.com.ar | 256 |
| 214 | Slot One | `slot-one` | www.slot-one.com.ar | 782 |
| 215 | Smartlife | `smartlife` | www.smartlife.com.ar | 204 |
| 216 | Sony Store | `sony` | store.sony.com.ar | 359 |
| 217 | Space Gamer | `spacegamer` | spacegamer.com.ar | 399 |
| 218 | Sporting | `sporting` | www.sporting.com.ar | 6831 |
| 219 | Sportline | `sportline` | www.sportline.com.ar | 6624 |
| 220 | Sportotal | `sportotal` | www.sportotal.com.ar | 6559 |
| 221 | Springwall | `springwall` | springwall.com.ar | 236 |
| 222 | Stihl | `stihl` | www.stihl.com.ar | 110 |
| 223 | Stock Center | `stock-center` | www.stockcenter.com.ar | 7738 |
| 224 | Sueño Dorado | `sueno-dorado` | suenodorado.com.ar | 104 |
| 225 | Sweet | `sweet` | www.sweet.com.ar | 706 |
| 226 | Tascani | `tascani` | www.tascani.com.ar | 1283 |
| 227 | Tatas Home | `tatas-home` | www.tatashome.com.ar | 143 |
| 228 | Taverniti | `taverniti` | taverniti.com.ar | 453 |
| 229 | Tevecompras | `tevecompras` | www.tevecompras.com | 131 |
| 230 | The Gamer Shop | `the-gamer-shop` | www.thegamershop.com.ar | 200 |
| 231 | Thermos | `thermos` | thermos.com.ar | 52 |
| 232 | Tidi | `tidi` | www.tidi.com.ar | 0 |
| 233 | Tienda Claro | `claro` | tienda.claro.com.ar | 411 |
| 234 | Tienda de Mascotas | `tienda-de-mascotas` | www.tiendademascotas.com.ar | 4624 |
| 235 | Tienda Personal | `personal` | www.personal.com.ar | 172 |
| 236 | Tienda Philips | `philips` | www.tienda.philips.com.ar | 158 |
| 237 | TiendaNewsan | `tiendanewsan` | tiendanewsan.com.ar | 25 |
| 238 | Tiendas Landmark | `tiendas-landmark` | www.tiendaslandmark.com.ar | 869 |
| 239 | Timberland | `timberland` | timberland.com.ar | 142 |
| 240 | Topper | `topper` | www.topper.com.ar | 932 |
| 241 | TotalPet | `totalpet` | www.totalpet.com.ar | 307 |
| 242 | Tramontina | `tramontina` | www.tramontina.com.ar | 812 |
| 243 | Tromen | `tromen` | tromen.com | 105 |
| 244 | TryHardware | `try-hardware` | try.com.ar | 1161 |
| 245 | Ultracomb | `ultracomb` | ultracomb.com.ar | 86 |
| 246 | Under Armour | `under-armour` | www.underarmour.com.ar | 358 |
| 247 | Unishop | `unishop` | unishop.com.ar | 5931 |
| 248 | VCC-IT Solutions | `vcc-it` | vccit.com.ar | 174 |
| 249 | Venex | `venex` | www.venex.com.ar | 0 |
| 250 | Vertex Retail | `vertex-retail` | www.vrx.com.ar | 75 |
| 251 | Wanama | `wanama` | www.wanama.com | 308 |
| 252 | Whirlpool | `whirlpool` | www.whirlpool.com.ar | 191 |
| 253 | XT-PC | `xt-pc` | www.xt-pc.com.ar | 0 |
| 254 | Yenny El Ateneo | `yenny-el-ateneo` | yenny-elateneo.com | 13093 |

## Archivos de esta etapa

- `docs/comparaya/comparaya-tiendas-2026-12-25.json` — snapshot con los 254 registros visibles, la exclusión y el estado de la fuente.
- `docs/comparaya/comparaya-tiendas-2026-12-25.csv` — planilla para revisar/priorizar: nombre, slug, dominio, productos, rating, reseñas y ventajas.

## Próximo paso (no ejecutado)

1. Confirmar que las 254 visibles son el universo correcto.
2. Investigar presencia en Mendoza por tienda: contacto, locales, envíos, provincias de cobertura.
3. Priorizar Mendoza y recién después evaluar integración al catálogo. Hoy no se agregó ninguna tienda ni se tocó el catálogo de MarketMax.
