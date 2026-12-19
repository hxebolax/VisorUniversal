# Visor Universal en NixOS y en cualquier Linux con Nix.
#
#   nix run github:hxebolax/VisorUniversal              probarlo
#   nix profile install github:hxebolax/VisorUniversal  instalarlo
#   nix develop                                         programar y probar
{
  description = "Visor Universal: lector de documentos accesible";

  inputs.nixpkgs.url = "github:NixOS/nixpkgs/nixos-unstable";

  outputs = { self, nixpkgs }:
    let
      sistemas = [ "x86_64-linux" "aarch64-linux" ];
      paraCada = f: nixpkgs.lib.genAttrs sistemas (s: f nixpkgs.legacyPackages.${s});

      bibliotecas = ps: with ps; [
        wxpython lxml pypdfium2 pypdf pdfplumber pillow cryptography
      ];

      # Programas que el visor busca en el PATH.
      externos = pkgs: [
        (pkgs.tesseract.override {
          enableLanguages = [ "spa" "eng" "fra" "ita" "por" "osd" ];
        })
        pkgs._7zz          # RAR y 7z
        pkgs.speechd       # voz
        pkgs.alsa-utils    # sonidos, si no hay PipeWire ni PulseAudio
        pkgs.xdg-utils     # abrir carpetas y enlaces
        pkgs.espeak-ng     # grabar el audio de un libro
        pkgs.lame          # y dejarlo en MP3
        pkgs.desktop-file-utils
        pkgs.shared-mime-info  # «Abrir con»
      ];
    in
    {
      packages = paraCada (pkgs:
        let
          python = pkgs.python3.withPackages bibliotecas;
        in
        {
          default = pkgs.stdenv.mkDerivation {
            pname = "visoruniversal";
            version = builtins.head (builtins.match ".*\nVERSION = \"([^\"]+)\".*"
              (builtins.readFile ./src/version.py));

            src = pkgs.lib.fileset.toSource {
              root = ./.;
              fileset = pkgs.lib.fileset.unions [
                ./src ./data/idiomas ./data/sonidos ./NOVEDADES.md
              ];
            };

            nativeBuildInputs = [ pkgs.wrapGAppsHook3 pkgs.copyDesktopItems ];
            buildInputs = [ pkgs.gtk3 ];

            desktopItems = [
              (pkgs.makeDesktopItem {
                name = "visoruniversal";
                desktopName = "Visor Universal";
                comment = "Lector de documentos accesible";
                exec = "visoruniversal %f";
                categories = [ "Office" "Viewer" "Accessibility" ];
              })
            ];

            # El programa escribe en «data», junto a su código, y el almacén de
            # Nix es de solo lectura: se copia a la carpeta del usuario la
            # primera vez y cada vez que cambia la versión instalada.  Lo que
            # haya guardado el usuario en «data» se conserva.
            installPhase = ''
              runHook preInstall
              mkdir -p $out/share/visoruniversal $out/bin
              cp -r src data NOVEDADES.md $out/share/visoruniversal/

              cat > $out/bin/visoruniversal <<LANZADOR
              #!${pkgs.runtimeShell}
              destino="\''${XDG_DATA_HOME:-\$HOME/.local/share}/visoruniversal"
              if [ "\$(cat "\$destino/.version" 2>/dev/null)" != "$out" ]; then
                mkdir -p "\$destino"
                rm -rf "\$destino/src"
                cp -rf --no-preserve=mode,ownership $out/share/visoruniversal/. "\$destino/"
                printf %s "$out" > "\$destino/.version"
              fi
              export VISOR_LANZADOR="$out/bin/visoruniversal"
              exec ${python}/bin/python "\$destino/src/main.py" "\$@"
              LANZADOR
              chmod +x $out/bin/visoruniversal
              runHook postInstall
            '';

            # --suffix: si el sistema ya tiene su Tesseract o su voz, mandan.
            preFixup = ''
              gappsWrapperArgs+=(--suffix PATH : ${pkgs.lib.makeBinPath (externos pkgs)})
              # Para la grabación de los libros DAISY.
              gappsWrapperArgs+=(--set-default VISOR_LIBMPV ${pkgs.mpv-unwrapped}/lib/libmpv.so)
            '';

            meta = {
              description = "Lector de documentos accesible";
              license = pkgs.lib.licenses.gpl3Only;
              mainProgram = "visoruniversal";
              platforms = sistemas;
            };
          };
        });

      devShells = paraCada (pkgs: {
        default = pkgs.mkShell {
          packages = [
            (pkgs.python3.withPackages (ps: bibliotecas ps ++ [ ps.pytest ]))
            pkgs.gtk3
          ] ++ externos pkgs;
          VISOR_LIBMPV = "${pkgs.mpv-unwrapped}/lib/libmpv.so";
        };
      });
    };
}
