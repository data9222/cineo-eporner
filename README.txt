# Cineo – EPORNER provider

## Publikacja na GitHubie
1. Utwórz publiczne repozytorium o nazwie `cineo-eporner`.
2. Wgraj do niego pliki z tego ZIP-a, zachowując katalog `providers/`.
3. W `repo.json` zamień `TWOJ_LOGIN` na swój login GitHub.
4. Zapisz zmianę i otwórz w przeglądarce:
   `https://raw.githubusercontent.com/TWOJ_LOGIN/cineo-eporner/main/repo.json`
5. W Cineo dodaj ten adres jako repozytorium.

## Zawartość
- `providers/eporner.py` – dostawca Cineo.
- `repo.json` – manifest repozytorium.

## SHA-256 pliku wtyczki
`1f4e54d5e4ae5c0e83961b29f309142a5cc5905c0660ea14721dbe5a4c5b07c1`

## Ograniczenia
Wtyczka wyszukuje filmy przez publiczny endpoint wyszukiwania EPORNER i próbuje
rozwiązać stronę wybranego filmu do publicznego adresu MP4/HLS. Nie omija logowania,
płatności, DRM ani innych zabezpieczeń. Serwis może zmienić API lub sposób odtwarzania;
działanie i zgodność strumieni trzeba sprawdzić w konkretnej wersji Cineo.

Dostawca wyszukuje po tytule przekazanym przez katalog TMDb Cineo. Nie jest to
samodzielna przeglądarka całego katalogu EPORNER.
