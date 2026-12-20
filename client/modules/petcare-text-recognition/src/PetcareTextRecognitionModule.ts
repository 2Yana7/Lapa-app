import { NativeModule, requireOptionalNativeModule } from 'expo';

declare class PetcareTextRecognitionModule extends NativeModule<{}> {
  recognizeText(uri: string): Promise<string>;
}

// в Expo Go нативного модуля нет: экран остаётся доступен с серверным OCR
export default requireOptionalNativeModule<PetcareTextRecognitionModule>('PetcareTextRecognition');
