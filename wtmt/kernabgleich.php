<?php

/**
 * Kernabgleich: Welche Klassen, statischen Methoden und Konstanten von webtrees ruft ein Modul auf,
 * die es in dieser webtrees-Fassung nicht (mehr) gibt oder die dort als veraltet markiert sind?
 *
 *   php kernabgleich.php <webtrees-ordner> <modul-ordner>
 *
 * Gelesen wird nur der Quelltext des Moduls (Tokens), ausgefuehrt wird davon nichts. Erkannt werden
 * `use`-Importe, `Klasse::methode()`, `Klasse::KONSTANTE`, `new Klasse`, `extends`, `implements`, `instanceof`.
 *
 * Aufrufe an Objekten (`$tree->methode()`, `$datum::KONSTANTE`) lassen sich ohne Typanalyse keiner Klasse zuordnen.
 * Dafuer gibt es eine grobe Probe: Kennt in diesem webtrees (app/, vendor/), im Modul und in PHP selbst KEINE Klasse
 * eine Methode oder Konstante dieses Namens, ist der Aufruf sehr wahrscheinlich tot ("unknown").
 *
 * Steht der Verweis in einem Zweig, dessen Bedingung mit method_exists(), class_exists(), version_compare() ...
 * nachfragt (oder steht der Name irgendwo in der Datei in so einer Frage), hat das Modul eine Weiche fuer mehrere
 * webtrees-Fassungen: der Fund gilt als "guarded".
 *
 * Ausgabe: JSON {geprueft: int, funde: [{datei, zeile, art, name, grund, anzahl}],
 *                aufrufe: {"M:klasse::methode"|"O:methode"|"F:funktion": {datei, zeile, anzahl, weiche}},
 *                fremd: {Klasse: {datei, zeile, anzahl, weiche}}}
 * grund: missing | deprecated | unknown | guarded-missing | guarded-unknown
 */

declare(strict_types=1);

if ($argc !== 3) {
    fwrite(STDERR, "usage: php kernabgleich.php <webtrees-dir> <module-dir>\n");
    exit(2);
}

$wt    = rtrim($argv[1], '/');
$modul = rtrim((string) realpath($argv[2]), '/');

require $wt . '/vendor/autoload.php';

const KERN      = 'fisharebest\\webtrees\\';
const AUSLASSEN = ['vendor', 'node_modules', 'tests', 'test', 'tmp', '.git', '.work', '.cache'];
const WEICHEN   = ['version_compare', 'method_exists', 'class_exists', 'enum_exists', 'interface_exists', 'trait_exists', 'defined', 'is_callable', 'function_exists'];

/**
 * Wie viele Argumente stehen in der Klammer ab Token $auf ("("), und welche sind benannt?
 *
 * @param list<PhpToken> $t
 *
 * @return array{0:int,1:list<string>} [Zahl der Argumente nach Position, Namen der benannten]
 */
function argumente(array $t, int $auf): array
{
    $n = count($t);
    $tiefe = 0;
    $zahl = 0;
    $leer = true;
    $benannt = [];
    for ($j = $auf; $j < $n; $j++) {
        $x = $t[$j]->text;
        if ($x === '(' || $x === '[' || $x === '{') {
            $tiefe++;
            $leer = $leer && $tiefe === 1;
        } elseif ($x === ')' || $x === ']' || $x === '}') {
            if (--$tiefe === 0) {
                break;
            }
        } elseif ($tiefe === 1 && $x === ',') {
            $zahl++;
            $leer = true;
        } elseif ($tiefe === 1) {
            // name: wert - ein benanntes Argument
            if ($leer && $t[$j]->id === T_STRING && isset($t[$j + 1]) && $t[$j + 1]->text === ':' ) {
                $benannt[] = $x;
                $zahl--;
            }
            $leer = false;
        }
    }
    // "a, b" hat ein Komma und zwei Argumente; "a, b," ebenfalls; "" hat keins
    $zahl += $leer ? 0 : 1;

    return [max(0, $zahl), $benannt];
}

/**
 * Bereiche (Token-Indizes), die hinter einer Versionsweiche stehen:
 * - if/elseif/else-Ketten, in deren Bedingung method_exists(), class_exists(), version_compare() ... vorkommt;
 * - endet ein solcher Zweig mit return oder throw, auch der Rest des umgebenden Blocks (frueher Ausstieg);
 * - sonst die Anweisung, in der die Abfrage steht (etwa ein ?:-Ausdruck).
 *
 * @param list<PhpToken> $t
 *
 * @return list<array{0:int,1:int}>
 */
function geschuetzt(array $t): array
{
    $n = count($t);
    $auf = static fn (PhpToken $x): bool => in_array($x->text, ['(', '[', '{'], true) || $x->id === T_CURLY_OPEN || $x->id === T_DOLLAR_OPEN_CURLY_BRACES;
    $zu  = static fn (PhpToken $x): bool => in_array($x->text, [')', ']', '}'], true);
    $passend = static function (int $start) use ($t, $n, $auf, $zu): int {
        for ($j = $start, $tiefe = 0; $j < $n; $j++) {
            if ($auf($t[$j])) {
                $tiefe++;
            } elseif ($zu($t[$j]) && --$tiefe === 0) {
                return $j;
            }
        }

        return $n - 1;
    };
    $istFrage = static fn (int $j): bool => $t[$j]->id === T_STRING && isset($t[$j + 1]) && $t[$j + 1]->text === '('
        && in_array(strtolower($t[$j]->text), WEICHEN, true)
        && !($j > 0 && in_array($t[$j - 1]->id, [T_OBJECT_OPERATOR, T_DOUBLE_COLON, T_FUNCTION], true));
    // Ende eines Zweigs, der bei $j beginnt: Block, alternative Syntax oder einzelne Anweisung
    $koerper = static function (int $j) use ($t, $n, $passend, $auf, $zu): int {
        if ($j < $n && $t[$j]->text === '{') {
            return $passend($j);
        }
        if ($j < $n && $t[$j]->text === ':') {
            for ($k = $j; $k < $n; $k++) {
                if (in_array($t[$k]->id, [T_ENDIF, T_ELSEIF, T_ELSE], true)) {
                    return $k - 1;
                }
            }
        }
        for ($k = $j, $tiefe = 0; $k < $n; $k++) {
            $tiefe += $auf($t[$k]) - $zu($t[$k]);
            if ($tiefe <= 0 && $t[$k]->text === ';') {
                return $k;
            }
        }

        return $n - 1;
    };
    // Ende des innersten Blocks, in dem $j steht
    $umgebend = static function (int $j) use ($t, $n, $passend): int {
        for ($k = $j - 1, $tiefe = 0; $k >= 0; $k--) {
            if ($t[$k]->text === '}') {
                $tiefe++;
            } elseif ($t[$k]->text === '{' || $t[$k]->id === T_CURLY_OPEN || $t[$k]->id === T_DOLLAR_OPEN_CURLY_BRACES) {
                if ($tiefe-- === 0) {
                    return $passend($k);
                }
            }
        }

        return $n - 1;
    };

    $bereiche = [];
    $erledigt = [];
    for ($i = 0; $i < $n; $i++) {
        if ($t[$i]->id !== T_IF || isset($erledigt[$i])) {
            continue;
        }
        $frage = $ausstieg = false;
        $j     = $i;
        while (true) {
            $klammer = $passend($j + 1);
            for ($k = $j + 1; $k <= $klammer; $k++) {
                $frage = $frage || $istFrage($k);
            }
            $ende = $koerper($klammer + 1);
            for ($k = $klammer + 1; $k <= $ende; $k++) {
                $ausstieg = $ausstieg || in_array($t[$k]->id, [T_RETURN, T_THROW], true);
            }
            $j = $ende + 1;
            if ($j < $n && $t[$j]->id === T_ELSEIF) {
                continue;
            }
            if ($j < $n && $t[$j]->id === T_ELSE && isset($t[$j + 1]) && $t[$j + 1]->id === T_IF) {
                $erledigt[$j + 1] = true;
                $j++;
                continue;
            }
            $ende = $j < $n && $t[$j]->id === T_ELSE ? $koerper($j + 1) : $j - 1;
            break;
        }
        if ($frage) {
            $bereiche[] = [$i, $ende];
            if ($ausstieg) {
                $bereiche[] = [$ende, $umgebend($i)];
            }
        }
    }

    // Abfragen ausserhalb von if: die Anweisung drumherum (z. B. $x = class_exists(...) ? A : B;)
    for ($i = 0; $i < $n; $i++) {
        if (!$istFrage($i)) {
            continue;
        }
        for ($von = $i, $tiefe = 0; $von > 0; $von--) {
            $x = $t[$von - 1];
            $tiefe += $zu($x) - $auf($x);
            if ($tiefe < 0 || ($tiefe === 0 && in_array($x->text, [';', '{', '}'], true))) {
                break;
            }
        }
        $bereiche[] = [$von, $koerper($von)];
    }

    return $bereiche;
}

/** @return list<string> */
function phpDateien(string $ordner): array
{
    $filter = new RecursiveCallbackFilterIterator(
        new RecursiveDirectoryIterator($ordner, FilesystemIterator::SKIP_DOTS),
        static fn (SplFileInfo $f): bool => $f->isDir()
            ? !in_array($f->getFilename(), AUSLASSEN, true)
            : in_array(strtolower($f->getExtension()), ['php', 'phtml'], true),
    );
    $dateien = [];
    foreach (new RecursiveIteratorIterator($filter) as $f) {
        $dateien[] = $f->getPathname();
    }
    sort($dateien);

    return $dateien;
}

/**
 * @return array{0:list<array{0:string,1:string|null,2:string,3:int}>,1:array<string,true>}
 *         [[Klasse, Mitglied, Art, Zeile], Weichen]; Art object-method/object-constant: Klasse ist leer
 */
function verweise(string $pfad): array
{
    $weichen = [];   // Namen, nach denen gefragt wird
    $alle = PhpToken::tokenize((string) file_get_contents($pfad));
    // Leerraum und Kommentare stoeren nur.
    $t = array_values(array_filter($alle, static fn (PhpToken $x): bool => !$x->isIgnorable()));
    $n = count($t);

    $ns    = '';
    $uses  = [];
    $tiefe = 0;
    $refs  = [];
    $namen = [T_STRING, T_NAME_QUALIFIED, T_NAME_FULLY_QUALIFIED];

    $aufloesen = static function (PhpToken $tok) use (&$ns, &$uses): string|null {
        $name = $tok->text;
        if ($tok->id === T_NAME_FULLY_QUALIFIED) {
            return ltrim($name, '\\');
        }
        if (in_array(strtolower($name), ['self', 'static', 'parent'], true)) {
            return null;
        }
        $teile = explode('\\', $name, 2);
        $alias = strtolower($teile[0]);
        if (isset($uses[$alias])) {
            return $uses[$alias] . (isset($teile[1]) ? '\\' . $teile[1] : '');
        }

        return ($ns === '' ? '' : $ns . '\\') . $name;
    };

    for ($i = 0; $i < $n; $i++) {
        $tok = $t[$i];

        // Weiche: method_exists(X::class, 'name'), class_exists('A\\B'), defined('A::B') ... - alle Namen darin merken.
        if ($tok->id === T_STRING && isset($t[$i + 1]) && $t[$i + 1]->text === '(' && in_array(strtolower($tok->text), WEICHEN, true)) {
            for ($j = $i + 2, $klammern = 1; $j < $n && $klammern > 0; $j++) {
                $klammern += ($t[$j]->text === '(') - ($t[$j]->text === ')');
                if ($t[$j]->id === T_CONSTANT_ENCAPSED_STRING) {
                    $weichen[strtolower(ltrim(stripslashes(substr($t[$j]->text, 1, -1)), '\\'))] = true;
                } elseif (in_array($t[$j]->id, $namen, true) && isset($t[$j + 2]) && $t[$j + 1]->id === T_DOUBLE_COLON && $t[$j + 2]->id === T_CLASS) {
                    $weichen[strtolower((string) $aufloesen($t[$j]))] = true;
                }
            }
        }

        // Aufruf einer Funktion: name( - nicht nach ->, ::, function, new
        if ($tok->id === T_STRING && $i > 0 && isset($t[$i + 1]) && $t[$i + 1]->text === '('
            && !in_array($t[$i - 1]->id, [T_OBJECT_OPERATOR, T_NULLSAFE_OBJECT_OPERATOR, T_DOUBLE_COLON, T_FUNCTION, T_NEW, T_NS_SEPARATOR], true)) {
            $refs[] = ['', $tok->text, 'function', $tok->line, $i, argumente($t, $i + 1)];
        }

        // Aufruf an einem Objekt: ->name( und ?->name(
        if (in_array($tok->id, [T_OBJECT_OPERATOR, T_NULLSAFE_OBJECT_OPERATOR], true) && isset($t[$i + 2]) && $t[$i + 1]->id === T_STRING && $t[$i + 2]->text === '(') {
            $refs[] = ['', $t[$i + 1]->text, 'object-method', $tok->line, $i, argumente($t, $i + 2)];
        }
        // Konstante an einem Ausdruck: $x::NAME, f()::NAME
        if ($tok->id === T_DOUBLE_COLON && $i > 0 && isset($t[$i + 1]) && $t[$i + 1]->id === T_STRING && !in_array($t[$i - 1]->id, [...$namen, T_STATIC], true)
            && !(isset($t[$i + 2]) && $t[$i + 2]->text === '(')) {
            $refs[] = ['', $t[$i + 1]->text, 'object-constant', $tok->line, $i];
        }

        if ($tok->text === '{' || $tok->id === T_CURLY_OPEN || $tok->id === T_DOLLAR_OPEN_CURLY_BRACES) {
            $tiefe++;
        } elseif ($tok->text === '}') {
            $tiefe--;
        } elseif ($tok->id === T_NAMESPACE && isset($t[$i + 1]) && in_array($t[$i + 1]->id, [T_STRING, T_NAME_QUALIFIED], true)) {
            $ns   = $t[$i + 1]->text;
            $uses = [];
        } elseif ($tok->id === T_USE && $tiefe === 0 && ($i === 0 || $t[$i - 1]->text !== ')')) {
            // use A\B; use A\B as C; use A\{B, C as D}; - "use function" und "use const" bleiben aussen vor.
            $j = $i + 1;
            if (in_array($t[$j]->id, [T_FUNCTION, T_CONST], true)) {
                continue;
            }
            $praefix = '';
            while ($j < $n && $t[$j]->text !== ';') {
                if (in_array($t[$j]->id, $namen, true)) {
                    $voll = $praefix . ltrim($t[$j]->text, '\\');
                    if (isset($t[$j + 1]) && $t[$j + 1]->text === '{') {
                        $praefix = $voll;
                        $j += 2;
                        continue;
                    }
                    if (isset($t[$j + 1]) && $t[$j + 1]->id === T_NS_SEPARATOR) {
                        $praefix = $voll . '\\';
                        $j += 3;
                        continue;
                    }
                    $alias = substr((string) strrchr('\\' . $voll, '\\'), 1);
                    if (isset($t[$j + 1], $t[$j + 2]) && $t[$j + 1]->id === T_AS) {
                        $alias = $t[$j + 2]->text;
                        $j += 2;
                    }
                    $uses[strtolower($alias)] = $voll;
                    $refs[] = [$voll, null, 'import', $t[$j]->line, $j];
                }
                $j++;
            }
            $i = $j;
        } elseif (in_array($tok->id, $namen, true) && isset($t[$i + 1], $t[$i + 2]) && $t[$i + 1]->id === T_DOUBLE_COLON) {
            $klasse = $aufloesen($tok);
            $glied  = $t[$i + 2];
            if ($klasse === null) {
                continue;
            }
            if ($glied->id === T_STRING && isset($t[$i + 3]) && $t[$i + 3]->text === '(') {
                $refs[] = [$klasse, $glied->text, 'method', $tok->line, $i, argumente($t, $i + 3)];
            } elseif ($glied->id === T_STRING) {
                $refs[] = [$klasse, $glied->text, 'constant', $tok->line, $i];
            } else {
                $refs[] = [$klasse, null, 'class', $tok->line, $i];
            }
        } elseif (in_array($tok->id, [T_NEW, T_EXTENDS, T_INSTANCEOF], true) && isset($t[$i + 1]) && in_array($t[$i + 1]->id, $namen, true)) {
            $klasse = $aufloesen($t[$i + 1]);
            if ($klasse !== null) {
                $refs[] = [$klasse, null, 'class', $tok->line, $i];
            }
        } elseif ($tok->id === T_IMPLEMENTS) {
            for ($j = $i + 1; $j < $n && $t[$j]->text !== '{'; $j++) {
                if (in_array($t[$j]->id, $namen, true) && ($klasse = $aufloesen($t[$j])) !== null) {
                    $refs[] = [$klasse, null, 'class', $t[$j]->line, $j];
                }
            }
        }
    }

    return [$refs, $weichen, geschuetzt($t)];
}

/**
 * Alle Methoden- und Konstantennamen, die irgendeine Klasse kennt: in den Ordnern (grob per Muster) und in PHP selbst.
 *
 * @param list<string> $ordner
 *
 * @return array{0:array<string,true>,1:array<string,true>} [Methoden (klein), Konstanten]
 */
function bekannteNamen(array $ordner): array
{
    $methoden = $konstanten = [];
    foreach ($ordner as $o) {
        if (!is_dir($o)) {
            continue;
        }
        foreach (new RecursiveIteratorIterator(new RecursiveDirectoryIterator($o, FilesystemIterator::SKIP_DOTS)) as $f) {
            if (!in_array(strtolower($f->getExtension()), ['php', 'phtml'], true)) {
                continue;
            }
            $text = (string) file_get_contents($f->getPathname());
            preg_match_all('/\bfunction\s+&?\s*([A-Za-z_]\w*)\s*\(/', $text, $m);
            foreach ($m[1] as $name) {
                $methoden[strtolower($name)] = true;
            }
            preg_match_all('/\b(?:const\s+(?:[\w\\\\?|]+\s+)?|case\s+)([A-Za-z_]\w*)\s*[=;]/', $text, $m);
            foreach ($m[1] as $name) {
                $konstanten[$name] = true;
            }
            // Methoden aus Docblocks (@method), wie Laravel sie fuer __call nutzt.
            preg_match_all('/@method\s+(?:static\s+)?(?:[^\s(]+\s+)?([A-Za-z_]\w*)\s*\(/', $text, $m);
            foreach ($m[1] as $name) {
                $methoden[strtolower($name)] = true;
            }
        }
    }
    foreach ([...get_declared_classes(), ...get_declared_interfaces()] as $klasse) {
        $rk = new ReflectionClass($klasse);
        if ($rk->isInternal()) {
            foreach ($rk->getMethods() as $methode) {
                $methoden[strtolower($methode->getName())] = true;
            }
            $konstanten += array_fill_keys(array_keys($rk->getConstants()), true);
        }
    }

    return [$methoden, $konstanten];
}

function gibtEs(string $klasse): bool
{
    try {
        return class_exists($klasse) || interface_exists($klasse) || trait_exists($klasse) || enum_exists($klasse);
    } catch (Throwable) {
        // Die Datei ist da, laesst sich aber ohne den Rest von webtrees nicht laden - kein Fund.
        return true;
    }
}

function veraltet(string|false $doc): bool
{
    return $doc !== false && str_contains($doc, '@deprecated');
}

$funde    = [];
$aufrufe  = [];   // alles, was das Modul an Methoden und Funktionen aufruft - fuer den Typvergleich zweier Fassungen
$fremd    = [];   // Klassen aus Bibliotheken (weder webtrees noch das Modul selbst)
$geprueft = 0;

// Je Aufruf die groesste Zahl uebergebener Argumente: Aendert sich ein Parameter, den das Modul nie uebergibt, ist es egal.
$merken = static function (array &$liste, string $schluessel, string $datei, int $zeile, bool $weiche, array $arg = [0, []]): void {
    if (isset($liste[$schluessel])) {
        $e = &$liste[$schluessel];
        $e['anzahl']++;
        $e['weiche']  = $e['weiche'] && $weiche;
        $e['benannt'] = array_values(array_unique([...$e['benannt'], ...$arg[1]]));
        if ($arg[0] > $e['args']) {
            [$e['args'], $e['datei'], $e['zeile']] = [$arg[0], $datei, $zeile];
        }
    } else {
        $liste[$schluessel] = ['datei' => $datei, 'zeile' => $zeile, 'anzahl' => 1, 'weiche' => $weiche, 'args' => $arg[0], 'benannt' => $arg[1]];
    }
};
[$methoden, $konstanten] = bekannteNamen([$wt . '/app', $wt . '/vendor', $modul]);

foreach (phpDateien($modul) as $pfad) {
    $datei = substr($pfad, strlen($modul) + 1);
    [$refs, $weichen, $bereiche] = verweise($pfad);

    foreach ($refs as $ref) {
        [$klasse, $glied, $art, $zeile, $fn] = $ref;
        $arg = $ref[5] ?? [0, []];
        // Weiche: der Name wird irgendwo in der Datei abgefragt, oder die Funktion drumherum fragt ueberhaupt nach etwas.
        $inWeiche = false;
        foreach ($bereiche as [$von, $bis]) {
            if ($fn >= $von && $fn <= $bis) {
                $inWeiche = true;
                break;
            }
        }

        if ($art === 'function') {
            $merken($aufrufe, 'F:' . strtolower((string) $glied), $datei, $zeile, $inWeiche, $arg);
            continue;
        }
        if ($art === 'object-method') {
            $merken($aufrufe, 'O:' . strtolower((string) $glied), $datei, $zeile, $inWeiche, $arg);
        } elseif ($art === 'method' && str_starts_with(strtolower($klasse), KERN)) {
            $merken($aufrufe, 'M:' . strtolower($klasse . '::' . $glied), $datei, $zeile, $inWeiche, $arg);
        } elseif ($klasse !== '' && str_contains($klasse, '\\') && !str_starts_with(strtolower($klasse), KERN)) {
            $merken($fremd, $klasse, $datei, $zeile, $inWeiche || isset($weichen[strtolower($klasse)]));
        }
        $grund   = null;
        $fundart = $art;

        if ($art === 'object-method' || $art === 'object-constant') {
            // Ohne Typ: nur melden, wenn den Namen ueberhaupt keine Klasse kennt.
            $geprueft++;
            $bekannt = $art === 'object-method' ? isset($methoden[strtolower((string) $glied)]) : isset($konstanten[(string) $glied]);
            if ($bekannt) {
                continue;
            }
            $name    = ($art === 'object-method' ? '->' . $glied . '()' : '::' . $glied) . '  (on an object)';
            $grund   = 'unknown';
            $weiche  = $inWeiche || isset($weichen[strtolower((string) $glied)]);
        } else {
            if (!str_starts_with(strtolower($klasse), KERN)) {
                continue;
            }
            $geprueft++;
            $name   = $klasse . ($glied === null ? '' : '::' . $glied . ($art === 'method' ? '()' : ''));
            $weiche = $inWeiche || isset($weichen[strtolower($klasse)])
                || ($glied !== null && (isset($weichen[strtolower($glied)]) || isset($weichen[strtolower($klasse . '::' . $glied)])));

            if (!gibtEs($klasse)) {
                [$name, $grund, $fundart] = [$klasse, 'missing', 'class'];
                $weiche = $inWeiche || isset($weichen[strtolower($klasse)]);
            } else {
                $rk = new ReflectionClass($klasse);
                if ($art === 'method' && $glied !== null) {
                    if (!$rk->hasMethod($glied)) {
                        $grund = $rk->hasMethod('__callStatic') ? null : 'missing';
                    } elseif (veraltet($rk->getMethod($glied)->getDocComment())) {
                        $grund = 'deprecated';
                    }
                } elseif ($art === 'constant' && $glied !== null) {
                    if (!$rk->hasConstant($glied)) {
                        $grund = 'missing';
                    } elseif (veraltet($rk->getReflectionConstant($glied)->getDocComment())) {
                        $grund = 'deprecated';
                    }
                } elseif (veraltet($rk->getDocComment())) {
                    $grund = 'deprecated';
                }
            }
        }

        if ($grund === null) {
            continue;
        }
        // Je Datei und Name eine Zeile. Ein blosser `use`-Import schadet PHP nicht; ob ein Fund geschuetzt ist,
        // entscheiden die Verwendungen. Nur wenn es gar keine gibt, zaehlt der Import.
        $schluessel = $datei . '|' . $name;
        $import     = $art === 'import';
        $f          = &$funde[$schluessel];
        if ($f === null) {
            $f = ['datei' => $datei, 'zeile' => $zeile, 'art' => $fundart === 'import' ? 'class' : $fundart, 'name' => $name,
                  'grund' => $grund, 'anzahl' => 0, 'verwendet' => 0, 'ungeschuetzt' => 0, 'nur_import_zeile' => $zeile];
        }
        $f['anzahl']++;
        if (!$import) {
            if ($f['verwendet'] === 0) {
                $f['zeile'] = $zeile;
            }
            $f['verwendet']++;
            if (!$weiche) {
                $f['ungeschuetzt']++;
            }
        }
        unset($f);
    }
}

foreach ($funde as &$f) {
    if ($f['grund'] !== 'deprecated' && $f['verwendet'] > 0 && $f['ungeschuetzt'] === 0) {
        $f['grund'] = 'guarded-' . $f['grund'];
    }
    unset($f['verwendet'], $f['ungeschuetzt'], $f['nur_import_zeile']);
}
unset($f);

echo json_encode(['geprueft' => $geprueft, 'funde' => array_values($funde), 'aufrufe' => $aufrufe, 'fremd' => $fremd], JSON_PRETTY_PRINT | JSON_UNESCAPED_SLASHES), "\n";
