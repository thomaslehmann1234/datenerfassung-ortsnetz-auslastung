<?php
declare(strict_types=1);

require_once __DIR__ . '/vendor/autoload.php';
require_once __DIR__ . '/victron-ortsnetz.php';

function check(bool $condition, string $message): void
{
    if (!$condition) {
        throw new RuntimeException($message);
    }
}

$values = ['l1' => null];
$stamps = ['l1' => 0.0];
recordNotification('l1', '{"value":242}', true, $values, $stamps);
check($values['l1'] === null && $stamps['l1'] === 0.0, 'Retained-Wert darf keinen Messwert erzeugen.');

recordNotification('l1', '{"value":230}', false, $values, $stamps);
check($values['l1'] === 230.0 && $stamps['l1'] > 0.0, 'Live-Wert und Empfangszeit fehlen.');
$receivedAt = $stamps['l1'];

recordNotification('l1', '{"value":242}', true, $values, $stamps);
check($values['l1'] === 230.0 && $stamps['l1'] === $receivedAt, 'Retained-Wert darf einen Live-Wert nicht ersetzen.');

recordNotification('l1', '{"value":null}', false, $values, $stamps);
check($values['l1'] === null, 'Live-Ungültigmeldung muss den Wert löschen.');
echo "MQTT-Nachrichten OK\n";

$caFile = tempnam(sys_get_temp_dir(), 'victron-ca-');
check($caFile !== false, 'Temporäre Datei konnte nicht erstellt werden.');
try {
    $settings = mqttSettings(['tls' => true, 'tls_ca_file' => $caFile]);
    check($settings->getTlsCertificateAuthorityFile() === $caFile, 'Konfigurierte CA-Datei fehlt.');
    check($settings->shouldTlsVerifyPeer(), 'TLS muss das Zertifikat prüfen.');
    check($settings->shouldTlsVerifyPeerName(), 'TLS muss den Broker-Namen prüfen.');
    check(!$settings->isTlsSelfSignedAllowed(), 'TLS darf keinem unbekannten selbst signierten Zertifikat vertrauen.');
} finally {
    unlink($caFile);
}

try {
    mqttSettings(['tls' => true, 'tls_ca_file' => $caFile]);
    throw new RuntimeException('Fehlende CA-Datei wurde akzeptiert.');
} catch (InvalidArgumentException $e) {
    check(str_contains($e->getMessage(), 'tls_ca_file'), 'Fehler muss tls_ca_file benennen.');
}
echo "TLS-Einstellungen OK\n";
