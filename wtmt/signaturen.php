<?php

/**
 * Signaturen einer webtrees-Fassung: Parameter- und Rueckgabetypen aller Methoden der Klassen unter app/
 * und der globalen Hilfsfunktionen (response(), route(), view() ...), dazu die mitgelieferten Bibliotheken.
 *
 *   php signaturen.php <webtrees-ordner>
 *
 * Zwei solche Auszuege nebeneinander zeigen, wo sich ein Typ geaendert hat, obwohl es den Namen noch gibt -
 * etwa eine Methode, die statt einer Zeichenkette jetzt ein Enum liefert.
 *
 * Ausgabe: JSON {methoden: {"Klasse::methode": {p: [[name, typ, optional]], r: typ}}, funktionen: {name: {...}},
 *                pakete: {name: [namensraum, ...]}}
 */

declare(strict_types=1);

if ($argc !== 2) {
    fwrite(STDERR, "usage: php signaturen.php <webtrees-dir>\n");
    exit(2);
}

$wt = rtrim((string) realpath($argv[1]), '/');

require $wt . '/vendor/autoload.php';

function typ(ReflectionType|null $t): string
{
    if ($t === null) {
        return 'mixed';
    }
    // Kurznamen reichen und lesen sich besser: Fisharebest\Webtrees\Enums\Sex -> Sex
    $teile = preg_split('/([|&()?])/', (string) $t, -1, PREG_SPLIT_DELIM_CAPTURE) ?: [];

    return implode('', array_map(static fn (string $x): string => str_contains($x, '\\') ? substr((string) strrchr($x, '\\'), 1) : $x, $teile));
}

/**
 * @return array{p:list<array{0:string,1:string,2:bool}>,r:string} Parameter [Name, Typ, optional] und Rueckgabetyp
 */
function signatur(ReflectionFunctionAbstract $f): array
{
    $parameter = [];
    foreach ($f->getParameters() as $p) {
        $parameter[] = [$p->getName(), typ($p->getType()) . ($p->isVariadic() ? '...' : ''), $p->isOptional()];
    }

    return ['p' => $parameter, 'r' => $f->hasReturnType() ? typ($f->getReturnType()) : 'mixed'];
}

$methoden = [];
$app      = $wt . '/app';

foreach (new RecursiveIteratorIterator(new RecursiveDirectoryIterator($app, FilesystemIterator::SKIP_DOTS)) as $datei) {
    // Klassendateien beginnen gross; functions.php und Aehnliches sind keine Klassen und schon geladen.
    if (strtolower($datei->getExtension()) !== 'php' || !ctype_upper($datei->getFilename()[0])) {
        continue;
    }
    // PSR-4: app/Services/TreeService.php -> Fisharebest\Webtrees\Services\TreeService
    $klasse = 'Fisharebest\\Webtrees\\' . str_replace('/', '\\', substr($datei->getPathname(), strlen($app) + 1, -4));

    try {
        if (!class_exists($klasse) && !interface_exists($klasse) && !trait_exists($klasse) && !enum_exists($klasse)) {
            continue;
        }
        $rk = new ReflectionClass($klasse);
        foreach ($rk->getMethods(ReflectionMethod::IS_PUBLIC | ReflectionMethod::IS_PROTECTED) as $m) {
            // Geerbtes nur bei der Klasse, die es festlegt - sonst steht jede Aenderung hundertfach da.
            if ($m->getDeclaringClass()->getName() === $rk->getName()) {
                $methoden[$klasse . '::' . $m->getName()] = signatur($m);
            }
        }
    } catch (Throwable) {
        // Laesst sich ohne den Rest von webtrees nicht laden - auslassen.
    }
}

$funktionen = [];
foreach (get_defined_functions()['user'] as $name) {
    $rf = new ReflectionFunction($name);
    if (str_starts_with((string) $rf->getFileName(), $app . '/')) {
        $funktionen[$rf->getName()] = signatur($rf);
    }
}

$pakete = [];
$liste  = json_decode((string) @file_get_contents($wt . '/vendor/composer/installed.json'), true);
foreach ($liste['packages'] ?? $liste ?? [] as $paket) {
    if (isset($paket['name'])) {
        // Namensraeume des Pakets (PSR-4), damit sich eine Klasse ihrem Paket zuordnen laesst
        $pakete[$paket['name']] = array_keys($paket['autoload']['psr-4'] ?? []);
    }
}

ksort($methoden);
ksort($funktionen);
ksort($pakete);

echo json_encode(['methoden' => $methoden, 'funktionen' => $funktionen, 'pakete' => $pakete], JSON_UNESCAPED_SLASHES), "\n";
